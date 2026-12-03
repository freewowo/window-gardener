#include "core.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace yd {
namespace {

// 帧率与 Windows 版 kDefs[] 保持一致：idle 200ms / crawl 150ms / fall 95ms。
struct ActionDef {
    const char* group;
    int frames;
    double sec;
    bool loop;
};

const ActionDef kActions[] = {
    { "sprites/idle",  4, 0.200, true },
    { "sprites/crawl", 4, 0.150, true },
    { "moves/fall",    2, 0.095, true },
};

const ActionDef& Def(State s) {
    return kActions[static_cast<int>(s)];
}

double Clamp(double v, double lo, double hi) {
    return std::max(lo, std::min(hi, v));
}

// 固定种子的小随机数，保证跨平台行为可复现，也方便离线测试。
double Rand(unsigned& seed) {
    seed = seed * 1664525u + 1013904223u;
    return (seed >> 8) / 16777216.0;
}

}  // namespace

PetCore::PetCore() {
    Reset(0, 0);
}

void PetCore::Reset(double x, double y) {
    x_ = x;
    y_ = y;
    vx_ = 0;
    vy_ = 0;
    dir_ = 1;
    state_ = State::Idle;
    frame_ = 0;
    frameAcc_ = 0;
    clock_ = 0;
    holdUntil_ = 1.0;
}

void PetCore::Advance(double dt) {
    const ActionDef& def = Def(state_);
    frameAcc_ += dt;
    while (frameAcc_ >= def.sec) {
        frameAcc_ -= def.sec;
        ++frame_;
        if (frame_ >= def.frames) {
            frame_ = def.loop ? 0 : def.frames - 1;
        }
    }
}

void PetCore::PickDirection() {
    dir_ = Rand(seed_) < 0.5 ? -1 : 1;
}

void PetCore::Update(double dt, const Ledge& ledge) {
    // 卡顿时不要一帧跳过整个窗台，和 Windows 版“宁可慢一点也别瞬移”一致。
    dt = std::min(dt, 0.05);
    clock_ += dt;

    if (state_ == State::Fall) {
        vy_ += 1600.0 * dt;
        y_ += vy_ * dt;
        x_ += vx_ * dt;
        if (ledge.valid && y_ >= ledge.y) {
            y_ = ledge.y;
            vy_ = 0;
            vx_ = 0;
            x_ = Clamp(x_, ledge.x0 + 30.0, ledge.x1 - 30.0);
            state_ = State::Idle;
            frame_ = 0;
            frameAcc_ = 0;
            holdUntil_ = clock_ + 0.8 + Rand(seed_) * 1.2;
        } else {
            Advance(dt);
            return;
        }
    }

    if (!ledge.valid || std::fabs(y_ - ledge.y) > 30.0) {
        state_ = State::Fall;
        vy_ = 0;
        vx_ = 0;
        frame_ = 0;
        frameAcc_ = 0;
        Advance(dt);
        return;
    }

    y_ = ledge.y;
    double left = ledge.x0 + 30.0;
    double right = ledge.x1 - 30.0;
    if (right < left) {
        left = ledge.x0;
        right = ledge.x1;
    }

    if (state_ == State::Idle && clock_ >= holdUntil_) {
        state_ = State::Crawl;
        frame_ = 0;
        frameAcc_ = 0;
        PickDirection();
        holdUntil_ = clock_ + 2.0 + Rand(seed_) * 4.0;
    }

    if (state_ == State::Crawl) {
        x_ += dir_ * 62.0 * dt;
        if (x_ < left) {
            x_ = left;
            dir_ = 1;
            if (Rand(seed_) < 0.5) {
                state_ = State::Idle;
                holdUntil_ = clock_ + 0.8 + Rand(seed_);
            }
        } else if (x_ > right) {
            x_ = right;
            dir_ = -1;
            if (Rand(seed_) < 0.5) {
                state_ = State::Idle;
                holdUntil_ = clock_ + 0.8 + Rand(seed_);
            }
        }
        if (state_ == State::Crawl && clock_ >= holdUntil_) {
            state_ = State::Idle;
            frame_ = 0;
            frameAcc_ = 0;
            holdUntil_ = clock_ + 0.8 + Rand(seed_) * 1.5;
        }
    }

    Advance(dt);
}

const char* PetCore::Group(State state) {
    return Def(state).group;
}

std::string PetCore::FrameName() const {
    char buf[96];
    std::snprintf(buf, sizeof(buf), "%s/f%02d.png", Group(state_), frame_ + 1);
    return std::string(buf);
}

}  // namespace yd

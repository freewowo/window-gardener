#include "core.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace yd {
namespace {

// 帧率与 Windows 版 kDefs[] 保持一致：idle 200ms / crawl 150ms / water 250ms / fall 95ms。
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
    { "sprites/water", 6, 0.250, false },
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
    nextJobAt_ = 3.0;
    jobPlant_ = -1;
    bitAcc_ = 0;
    bits_.clear();
    gardens_.clear();
}

const GardenCore& PetCore::garden() const {
    static const GardenCore kEmpty;
    auto it = gardens_.find(activeKey_);
    return it == gardens_.end() ? kEmpty : it->second;
}

double PetCore::BandWidth(const Ledge& ledge) {
    return std::max(60.0, (ledge.x1 - ledge.x0) - 22.0 - 118.0);
}

double PetCore::PlantX(const Ledge& ledge, double u) {
    return ledge.x0 + 22.0 + Clamp(u, 0.0, 1.0) * BandWidth(ledge);
}

void PetCore::Advance(double dt) {
    const ActionDef& def = Def(state_);
    frameAcc_ += dt;
    while (frameAcc_ >= def.sec) {
        frameAcc_ -= def.sec;
        ++frame_;
        if (frame_ >= def.frames) {
            frame_ = def.loop ? 0 : def.frames - 1;
            if (!def.loop) break;
        }
    }
}

void PetCore::PickDirection() {
    dir_ = Rand(seed_) < 0.5 ? -1 : 1;
}

void PetCore::SpawnSplash(double x, double y, int n, double power) {
    for (int i = 0; i < n; ++i) {
        WaterBit b;
        b.x = x + (Rand(seed_) - 0.5) * 9.0;
        b.y = y - Rand(seed_) * 3.0;
        b.vx = (Rand(seed_) - 0.5) * 70.0 * power;
        b.vy = -(35.0 + Rand(seed_) * 55.0) * power;
        b.maxLife = 0.34 + Rand(seed_) * 0.12;
        b.life = b.maxLife;
        b.targetY = y;
        b.splash = true;
        if (bits_.size() < 300) bits_.push_back(b);
    }
}

void PetCore::SpawnDrops(double dt, const Ledge& ledge) {
    if (jobPlant_ < 0) return;
    const GardenCore& g = garden();
    if (jobPlant_ >= static_cast<int>(g.plants().size())) return;

    const double plantX = PlantX(ledge, g.plants()[jobPlant_].u);
    // 浇水动画统一朝右：猫站在花左侧约 30pt，壶口就在脚边，水落向花心。
    const double sx = x_ + 30.0;
    const double sy = y_ - 24.0;
    const double ty = ledge.y;
    const double fall = ty - sy;

    bitAcc_ += dt;
    while (bitAcc_ >= 0.019) {
        bitAcc_ -= 0.019;
        double tf = 0.0;
        if (fall > 4.0) {
            tf = (-90.0 + std::sqrt(8100.0 + 1800.0 * fall)) / 900.0;
        }
        WaterBit b;
        b.x = sx + (Rand(seed_) - 0.5) * 4.0;
        b.y = sy;
        b.vx = (tf > 0.01 ? (plantX - sx) / tf : 0.0) + (Rand(seed_) - 0.5) * 16.0;
        b.vy = 90.0;
        b.maxLife = 3.0;
        b.life = 3.0;
        b.targetY = ty;
        b.splash = false;
        if (bits_.size() < 300) bits_.push_back(b);
    }
}

void PetCore::UpdateBits(double dt) {
    for (size_t i = 0; i < bits_.size();) {
        WaterBit& b = bits_[i];
        b.life -= dt;
        if (b.splash) {
            b.vy += 420.0 * dt;
        } else {
            b.vy += 900.0 * dt;
        }
        b.x += b.vx * dt;
        b.y += b.vy * dt;

        if (!b.splash && b.y >= b.targetY) {
            SpawnSplash(b.x, b.targetY, 4, 1.0);
            bits_.erase(bits_.begin() + static_cast<ptrdiff_t>(i));
            continue;
        }
        if (b.life <= 0.0) {
            bits_.erase(bits_.begin() + static_cast<ptrdiff_t>(i));
            continue;
        }
        ++i;
    }
}

void PetCore::Update(double dt, const Ledge& ledge) {
    // 卡顿时不要一帧跳过整个窗台，和 Windows 版“宁可慢一点也别瞬移”一致。
    dt = std::min(dt, 0.05);
    clock_ += dt;
    activeKey_ = ledge.key;

    GardenCore& g = gardens_[activeKey_];
    if (ledge.valid) {
        const double width = ledge.x1 - ledge.x0;
        if (std::fabs(g.width() - width) > 1.0) g.Layout(width, ledge.species);
    }
    g.Advance(dt);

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
            UpdateBits(dt);
            return;
        }
    }

    if (!ledge.valid || std::fabs(y_ - ledge.y) > 30.0) {
        jobPlant_ = -1;  // 失去窗台：手上这趟活作废
        state_ = State::Fall;
        vy_ = 0;
        vx_ = 0;
        frame_ = 0;
        frameAcc_ = 0;
        Advance(dt);
        UpdateBits(dt);
        return;
    }

    y_ = ledge.y;
    double left = ledge.x0 + 30.0;
    double right = ledge.x1 - 30.0;
    if (right < left) {
        left = ledge.x0;
        right = ledge.x1;
    }
    x_ = Clamp(x_, left, right);

    if (jobPlant_ >= 0) {
        if (jobPlant_ >= static_cast<int>(g.plants().size())) {
            jobPlant_ = -1;
            state_ = State::Idle;
            holdUntil_ = clock_ + 0.8;
        } else if (state_ == State::Water) {
            if (clock_ >= jobEnd_) {
                const int done = jobPlant_;
                g.Water(done);
                SpawnSplash(PlantX(ledge, g.plants()[done].u), ledge.y - 26.0, 7, 1.0);
                jobPlant_ = -1;
                state_ = State::Idle;
                frame_ = 0;
                frameAcc_ = 0;
                holdUntil_ = clock_ + 0.5;
                nextJobAt_ = clock_ + 2.5 + Rand(seed_) * 3.5;
            }
        } else {
            const double plantX = PlantX(ledge, g.plants()[jobPlant_].u);
            const double goal = Clamp(plantX - 30.0, left, right);
            if (std::fabs(goal - x_) > 6.0) {
                if (state_ != State::Crawl) {
                    state_ = State::Crawl;
                    frame_ = 0;
                    frameAcc_ = 0;
                }
                dir_ = goal > x_ ? 1 : -1;
                x_ = Clamp(x_ + dir_ * 62.0 * dt, left, right);
            } else {
                x_ = goal;
                state_ = State::Water;
                frame_ = 0;
                frameAcc_ = 0;
                dir_ = 1;  // 浇水统一朝右
                jobEnd_ = clock_ + 1.5;
            }
        }
    } else {
        if (state_ == State::Idle && clock_ >= holdUntil_) {
            int target = (clock_ >= nextJobAt_) ? g.Thirstiest() : -1;
            if (target >= 0) {
                jobPlant_ = target;
            } else {
                state_ = State::Crawl;
                frame_ = 0;
                frameAcc_ = 0;
                PickDirection();
                holdUntil_ = clock_ + 2.0 + Rand(seed_) * 4.0;
            }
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
    }

    Advance(dt);
    if (state_ == State::Water && frame_ >= 2 && frame_ <= 4) SpawnDrops(dt, ledge);
    UpdateBits(dt);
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

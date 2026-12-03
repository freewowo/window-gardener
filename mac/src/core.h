#pragma once

#include <string>

namespace yd {

// 屏幕坐标统一约定：原点在主显示器左上角，x 向右，y 向下，单位为 point。
// AppKit 的 frame 原点在左下角，只在平台层做一次转换。
struct Point {
    double x = 0;
    double y = 0;
};

// 一条可站立的窗台：脚底 y == y，活动范围 [x0, x1]。
struct Ledge {
    bool valid = false;
    double x0 = 0;
    double x1 = 0;
    double y = 0;
};

enum class State {
    Idle = 0,
    Crawl = 1,
    Fall = 2,
};

// 第一阶段的可移植小状态机：站立 / 沿窗台散步 / 失去窗台后下落。
// 后续会把 Windows 版 Tick() 的状态逐步搬进来；这一层不允许出现平台 API。
class PetCore {
public:
    PetCore();

    void Reset(double x, double y);
    void Update(double dt, const Ledge& ledge);

    Point Feet() const { return { x_, y_ }; }
    State state() const { return state_; }
    int frame() const { return frame_; }
    bool faceLeft() const { return dir_ < 0; }

    // 返回 bundle 内的相对路径，例如 "sprites/crawl/f03.png"。
    std::string FrameName() const;
    static const char* Group(State state);

private:
    void Advance(double dt);
    void PickDirection();

    double x_ = 0;
    double y_ = 0;
    double vx_ = 0;
    double vy_ = 0;
    int dir_ = 1;
    State state_ = State::Idle;
    int frame_ = 0;
    double frameAcc_ = 0;
    double clock_ = 0;
    double holdUntil_ = 0;
    unsigned seed_ = 1234567u;
};

}  // namespace yd

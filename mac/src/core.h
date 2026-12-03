#pragma once

#include <map>
#include <string>
#include <vector>

#include "garden.h"

namespace yd {

// 屏幕坐标统一约定：原点在主显示器左上角，x 向右，y 向下，单位为 point。
// AppKit 的 frame 原点在左下角，只在平台层做一次转换。
struct Point {
    double x = 0;
    double y = 0;
};

// 一条可站立的窗台：脚底 y == y，活动范围 [x0, x1]。
// key 用来区分不同窗口的花园（macOS 上取前台 PID）；species 按窗口身份决定的招牌植物。
struct Ledge {
    bool valid = false;
    double x0 = 0;
    double x1 = 0;
    double y = 0;
    unsigned key = 0;
    int species = 0;
};

enum class State {
    Idle = 0,
    Crawl = 1,
    Fall = 2,
    Water = 3,
};

// 浇水粒子，坐标是世界坐标（point，y 向下），平台层只负责画圆点。
struct WaterBit {
    double x = 0;
    double y = 0;
    double vx = 0;
    double vy = 0;
    double life = 0;
    double maxLife = 0;
    double targetY = 0;
    bool splash = false;
};

// 平台无关的小状态机：站立 / 散步 / 下落 / 走到花前浇水。
// 花园按 Ledge.key 分别保存，切回旧窗口时那一排花还在。
// 这一层不允许出现 Win32 或 AppKit API。
class PetCore {
public:
    PetCore();

    void Reset(double x, double y);
    void Update(double dt, const Ledge& ledge);

    Point Feet() const { return { x_, y_ }; }
    State state() const { return state_; }
    int frame() const { return frame_; }
    bool faceLeft() const { return dir_ < 0; }
    int jobPlant() const { return jobPlant_; }

    GardenCore& garden() { return gardens_[activeKey_]; }
    const GardenCore& garden() const;
    const std::vector<WaterBit>& waterBits() const { return bits_; }

    // 返回 bundle 内的相对路径，例如 "sprites/crawl/f03.png"。
    std::string FrameName() const;
    static const char* Group(State state);

    // 花在种植带里的世界 x；平台层画植物和核心算浇水站位必须用同一个函数。
    static double BandWidth(const Ledge& ledge);
    static double PlantX(const Ledge& ledge, double u);

private:
    void Advance(double dt);
    void PickDirection();
    void SpawnDrops(double dt, const Ledge& ledge);
    void SpawnSplash(double x, double y, int n, double power);
    void UpdateBits(double dt);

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

    std::map<unsigned, GardenCore> gardens_;
    unsigned activeKey_ = 0;
    int jobPlant_ = -1;
    double jobEnd_ = 0;
    double nextJobAt_ = 3.0;
    double bitAcc_ = 0;
    std::vector<WaterBit> bits_;
};

}  // namespace yd

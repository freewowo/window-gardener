#include "garden.h"

#include <algorithm>
#include <cmath>
#include <cstdio>

namespace yd {
namespace {

// 与 Windows 版 LayoutGarden() 同一套几何：左边留 22pt 给猫，右边留 118pt 当猫的活动区。
constexpr double kLeftPad = 22.0;
constexpr double kRightPad = 118.0;
constexpr double kMinGap = 46.0;

const char* kNames[kFlowerCount] = {
    "薄荷", "雏菊", "多肉", "玫瑰", "满天星", "向日葵", "郁金香", "绣球"
};

// 首次打开时的长势错开，免得一排花同时冒头。
const int kStartStage[6] = { 2, 1, 0, 1, 2, 0 };

int ClampInt(int v, int lo, int hi) {
    return std::max(lo, std::min(hi, v));
}

double ClampD(double v, double lo, double hi) {
    return std::max(lo, std::min(hi, v));
}

int PlantCount(int width) {
    int n;
    if (width < 400) n = 2;
    else if (width < 1000) n = 4;
    else if (width < 1600) n = 6;
    else n = 8;
    return n;
}

}  // namespace

double GardenCore::Rand() {
    seed_ = seed_ * 1664525u + 1013904223u;
    return (seed_ >> 8) / 16777216.0;
}

void GardenCore::SetPlan(const std::vector<PlantPlan>& plan) {
    plan_ = plan;
    std::sort(plan_.begin(), plan_.end(),
              [](const PlantPlan& a, const PlantPlan& b) { return a.u < b.u; });
}

void GardenCore::ClearPlan() {
    plan_.clear();
}

void GardenCore::Layout(double width, int species) {
    width_ = std::max(60.0, width);
    species_ = ClampInt(species, 0, kFlowerCount - 1);

    // 手选花单要按实际像素间距过滤太挤的；自动铺按窗宽算株数。
    std::vector<PlantPlan> usable;
    double band = std::max(60.0, width_ - kLeftPad - kRightPad);
    double lastU = -1.0;
    for (const PlantPlan& it : plan_) {
        double u = ClampD(it.u, 0.03, 0.96);
        if (lastU >= 0 && (u - lastU) * band < kMinGap - 3.0) continue;
        usable.push_back(PlantPlan{ u, ClampInt(it.sp, 0, kFlowerCount - 1),
                                    ClampInt(it.stage, 0, 2) });
        lastU = u;
    }

    std::vector<Plant> prev = plants_;
    if (usable.empty()) {
        LayoutAuto(static_cast<int>(width_), species_);
    } else {
        LayoutPlanned(static_cast<int>(width_), species_);
        // 位置差 12pt 以内认成同一株，把水、阶段等运行时状态带回来。
        double tolU = 12.0 / band;
        for (Plant& p : plants_) {
            int best = -1;
            double bestD = tolU;
            for (int k = 0; k < static_cast<int>(prev.size()); ++k) {
                double d = std::fabs(prev[k].u - p.u);
                if (d < bestD) {
                    bestD = d;
                    best = k;
                }
            }
            if (best < 0) continue;
            p.water = prev[best].water;
            p.grow = prev[best].grow;
            p.wet = prev[best].wet;
            p.yJit = prev[best].yJit;
            p.stage = prev[best].stage;
        }
    }

    fresh_ = false;
}

void GardenCore::LayoutAuto(int width, int species) {
    int n = PlantCount(width);
    plants_.resize(n);
    for (int i = 0; i < n; ++i) {
        Plant& p = plants_[i];
        double base = (i + 1.0) / (n + 1.0);
        p.u = ClampD(base + (Rand() - 0.5) * 0.05, 0.04, 0.96);
        p.yJit = static_cast<int>(Rand() * 3.0);
        p.stage = fresh_ ? 0 : kStartStage[i % 6];
        // 重置时只给一点点水，猫会挨个浇；平时给半壶，过一阵就有活干。
        p.water = fresh_ ? 0.16 + 0.02 * i : 0.5;
        p.grow = fresh_ ? Rand() * 0.30 : Rand() * 0.45;
        p.pop = 0.75;
        p.wet = 0.0;
        if (i == 0) p.sp = species;
        else if (Rand() < 0.62) p.sp = species;
        else p.sp = static_cast<int>(Rand() * kFlowerCount) % kFlowerCount;
    }
}

void GardenCore::LayoutPlanned(int width, int species) {
    (void)species;
    double band = std::max(60.0, static_cast<double>(width) - kLeftPad - kRightPad);
    double lastU = -1.0;
    std::vector<PlantPlan> use;
    for (const PlantPlan& it : plan_) {
        double u = ClampD(it.u, 0.03, 0.96);
        if (lastU >= 0 && (u - lastU) * band < kMinGap - 3.0) continue;
        use.push_back(it);
        lastU = u;
    }
    size_t oldSize = plants_.size();
    plants_.resize(use.size());
    for (size_t i = 0; i < use.size(); ++i) {
        Plant& p = plants_[i];
        bool isNew = i >= oldSize;
        p.u = use[i].u;
        p.sp = ClampInt(use[i].sp, 0, kFlowerCount - 1);
        if (isNew || fresh_) p.stage = ClampInt(use[i].stage, 0, 2);
        p.yJit = static_cast<int>(Rand() * 3.0);
        p.water = fresh_ ? 0.16 + 0.02 * static_cast<int>(i) : 0.5;
        p.grow = 0.0;
        p.pop = isNew ? 0.75 : 0.0;
        p.wet = 0.0;
    }
}

void GardenCore::Reset(double width, int species) {
    plants_.clear();
    fresh_ = true;
    Layout(width, species);
}

void GardenCore::Advance(double dt) {
    constexpr double kWaterLife = 150.0;
    constexpr double kGrowTime = 95.0;
    constexpr double kThirsty = 0.30;
    for (Plant& p : plants_) {
        p.water = std::max(0.0, p.water - dt / kWaterLife);
        if (p.water > kThirsty && p.stage < 2) {
            p.grow += dt / kGrowTime;
            if (p.grow >= 1.0) {
                p.grow = 0.0;
                ++p.stage;
                p.pop = 1.0;
            }
        }
        if (p.pop > 0.0) p.pop = std::max(0.0, p.pop - dt / 0.4);
        if (p.wet > 0.0) p.wet = std::max(0.0, p.wet - dt / 2.4);
    }
}

int GardenCore::Thirstiest() const {
    int bestGrow = -1;
    double lowGrow = 0.55;
    for (int i = 0; i < static_cast<int>(plants_.size()); ++i) {
        const Plant& p = plants_[i];
        if (p.stage < 2 && p.water < lowGrow) {
            lowGrow = p.water;
            bestGrow = i;
        }
    }
    if (bestGrow >= 0) return bestGrow;

    int best = -1;
    double low = 0.30;
    for (int i = 0; i < static_cast<int>(plants_.size()); ++i) {
        if (plants_[i].water < low) {
            low = plants_[i].water;
            best = i;
        }
    }
    return best;
}

bool GardenCore::Water(int idx) {
    if (idx < 0 || idx >= static_cast<int>(plants_.size())) return false;
    Plant& p = plants_[idx];
    p.water = 1.0;
    p.pop = 1.0;
    p.wet = 1.0;
    return true;
}

std::string GardenCore::FrameName(int sp, int stage) {
    int idx = ClampInt(sp, 0, kFlowerCount - 1) * kStageCount + ClampInt(stage, 0, 2) + 1;
    char buf[48];
    std::snprintf(buf, sizeof(buf), "plants/p%d.png", idx);
    return std::string(buf);
}

const char* GardenCore::FlowerName(int sp) {
    return kNames[ClampInt(sp, 0, kFlowerCount - 1)];
}

}  // namespace yd

#pragma once

#include <string>
#include <vector>

namespace yd {

// 与 Windows 版一致：8 种植物 × 3 个生长阶段，素材 plants/p1.png .. p24.png。
constexpr int kFlowerCount = 8;
constexpr int kStageCount = 3;

struct Plant {
    int sp = 0;          // 物种 0..7
    int stage = 0;       // 0 嫩芽 / 1 小株 / 2 成株
    double u = 0.5;      // 沿窗台种植带的位置 0..1
    double yJit = 0.0;   // 纵向抖动（pt）
    double water = 1.0;  // 水分 0..1
    double grow = 0.0;   // 升到下一阶段的进度 0..1
    double pop = 0.0;    // 刚长出来弹一下 1→0
    double wet = 0.0;    // 刚浇过水的叶面高光 1→0
};

// 用户手选的花单：u 是比例位置，st 是阶段。与 Windows 的 g_flowerPlan 同义。
struct PlantPlan {
    double u = 0.5;
    int sp = 0;
    int stage = 0;
};

// 平台无关的花园状态：只做布局、水分、生长，不碰窗口/DPI/画图。
// 数值常量对齐 Windows 版 AdvanceGarden()：150 秒喝干、水位 >0.30 才长、95 秒升一级。
class GardenCore {
public:
    void SetPlan(const std::vector<PlantPlan>& plan);
    void ClearPlan();

    // 按当前窗台宽度铺花；第一次调用会生成新植株，之后保留位置/水分/阶段。
    void Layout(double width, int species);
    // 重置：清空后全部从嫩芽开始，带一点点水，等猫挨个浇。
    void Reset(double width, int species);

    void Advance(double dt);

    // 还没长成的渴苗优先；其次才是任何低于渴线的花。找不到返回 -1。
    int Thirstiest() const;
    // 浇透一株：水分回满并弹一下、挂上叶面高光。
    bool Water(int idx);

    bool empty() const { return plants_.empty(); }
    const std::vector<Plant>& plants() const { return plants_; }
    std::vector<Plant>& mutablePlants() { return plants_; }
    double width() const { return width_; }
    int species() const { return species_; }

    static std::string FrameName(int sp, int stage);
    static const char* FlowerName(int sp);

private:
    void LayoutAuto(int width, int species);
    void LayoutPlanned(int width, int species);
    double Rand();

    double width_ = 0;
    int species_ = 0;
    bool fresh_ = false;
    unsigned seed_ = 20261204u;
    std::vector<Plant> plants_;
    std::vector<PlantPlan> plan_;
};

}  // namespace yd

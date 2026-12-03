// 在 Windows / Linux 上也能跑的逻辑自检：
// 编译：g++ -std=c++17 -Wall -Wextra -Imac/src mac/tests/core_smoke.cpp
//       mac/src/core.cpp mac/src/garden.cpp -o core_smoke
#include "core.h"

#include <cassert>
#include <cmath>
#include <iostream>
#include <string>

namespace {

yd::Ledge TestLedge(unsigned key = 7) {
    yd::Ledge ledge;
    ledge.valid = true;
    ledge.x0 = 0;
    ledge.x1 = 400;
    ledge.y = 200;
    ledge.key = key;
    ledge.species = 0;
    return ledge;
}

void Run(yd::PetCore& pet, const yd::Ledge& ledge, double seconds) {
    const double dt = 1.0 / 60.0;
    const int steps = static_cast<int>(seconds / dt);
    for (int i = 0; i < steps; ++i) pet.Update(dt, ledge);
}

}  // namespace

int main() {
    yd::PetCore pet;
    pet.Reset(100, 200);
    yd::Ledge ledge = TestLedge();

    // 1. 站立 → 散步：脚始终贴着窗台，活动范围不出界。
    bool crawled = false;
    for (int i = 0; i < 600; ++i) {
        pet.Update(1.0 / 60.0, ledge);
        if (pet.state() == yd::State::Crawl) crawled = true;
        assert(std::fabs(pet.Feet().y - ledge.y) < 0.001);
        assert(pet.Feet().x >= ledge.x0 + 29.0 && pet.Feet().x <= ledge.x1 - 29.0);
    }
    assert(crawled);

    // 2. 失去窗台 → 下落 → 落到新窗台。
    yd::Ledge none;
    for (int i = 0; i < 120; ++i) pet.Update(1.0 / 60.0, none);
    assert(pet.state() == yd::State::Fall);
    assert(pet.Feet().y > ledge.y);

    ledge.y = 400;
    for (int i = 0; i < 400; ++i) pet.Update(1.0 / 60.0, ledge);
    assert(pet.state() != yd::State::Fall);
    assert(std::fabs(pet.Feet().y - 400.0) < 0.001);
    assert(pet.FrameName().rfind("sprites/", 0) == 0);

    // 3. 花园按窗宽铺花，素材名落在 p1..p24。
    pet.Reset(100, 200);
    ledge = TestLedge();
    Run(pet, ledge, 0.2);
    const auto& plants = pet.garden().plants();
    assert(plants.size() >= 2);
    for (const yd::Plant& p : plants) {
        const std::string name = yd::GardenCore::FrameName(p.sp, p.stage);
        assert(name.rfind("plants/p", 0) == 0);
        const int idx = std::stoi(name.substr(8, name.size() - 10));
        assert(idx >= 1 && idx <= 24);
    }

    // 4. 猫会走到渴花前播放 6 帧浇水动作，并喷出水滴。
    bool watered = false;
    bool sawDrops = false;
    pet.garden().mutablePlants()[0].stage = 0;
    pet.garden().mutablePlants()[0].water = 0.2;  // 指定一株渴嫩芽，它一定是首选
    for (int i = 0; i < 60 * 20; ++i) {
        pet.Update(1.0 / 60.0, ledge);
        if (pet.state() == yd::State::Water) {
            watered = true;
            const std::string name = pet.FrameName();
            assert(name.rfind("sprites/water/f", 0) == 0);
        }
        if (!pet.waterBits().empty()) sawDrops = true;
    }
    assert(watered);
    assert(sawDrops);
    assert(pet.garden().plants()[0].water > 0.8);  // 浇满后这 20 秒里只会掉一点点

    // 5. 浇透之后水位高于渴线，95 秒能长一级。
    yd::GardenCore& g = pet.garden();
    int stageBefore = g.plants()[0].stage;
    g.Water(0);
    g.Advance(96.0);
    assert(g.plants()[0].stage > stageBefore || stageBefore == 2);

    // 6. 不同窗口各自留着一份花园。
    yd::Ledge other = TestLedge(99);
    other.x1 = 1200;  // 宽度跨过 1000 档，株数从 4 变 6
    Run(pet, other, 1.0);
    assert(pet.garden().plants().size() > plants.size());
    Run(pet, ledge, 0.2);
    assert(pet.garden().plants().size() == plants.size());

    std::cout << "core smoke ok (garden + watering)\n";
    return 0;
}

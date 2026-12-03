// 在 Windows 上也能跑的逻辑自检：
//   g++ -std=c++17 -Isrc tests/core_smoke.cpp src/core.cpp -o core_smoke.exe && core_smoke.exe
#include "core.h"

#include <cassert>
#include <cmath>
#include <iostream>

int main() {
    yd::PetCore pet;
    pet.Reset(100, 200);

    yd::Ledge ledge;
    ledge.valid = true;
    ledge.x0 = 0;
    ledge.x1 = 400;
    ledge.y = 200;

    bool crawled = false;
    for (int i = 0; i < 600; ++i) {
        pet.Update(1.0 / 60.0, ledge);
        if (pet.state() == yd::State::Crawl) crawled = true;
        assert(std::fabs(pet.Feet().y - ledge.y) < 0.001);
        assert(pet.Feet().x >= ledge.x0 + 29.0 && pet.Feet().x <= ledge.x1 - 29.0);
    }
    assert(crawled);

    yd::Ledge none;
    for (int i = 0; i < 120; ++i) pet.Update(1.0 / 60.0, none);
    assert(pet.state() == yd::State::Fall);
    assert(pet.Feet().y > ledge.y);

    ledge.y = 400;
    for (int i = 0; i < 400; ++i) pet.Update(1.0 / 60.0, ledge);
    assert(pet.state() != yd::State::Fall);
    assert(std::fabs(pet.Feet().y - 400.0) < 0.001);

    assert(pet.FrameName().rfind("sprites/", 0) == 0);
    std::cout << "core smoke ok\n";
    return 0;
}

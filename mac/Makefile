# macOS 阶段一构建：在 Mac 上执行 `make`，产物 WindowGardener.app。
# 不依赖 Xcode 工程，只需要 Command Line Tools（clang++ / make / python3）。
#
# make       构建 .app
# make run   构建并打开
# make clean 删除 .app
#
# 第二阶段已加入「花园条 + 浇水动作」；设置面板、抚摸/拖拽/蝴蝶仍在后续阶段。
# 本文件在 Windows 上无意义；Windows 版仍按 src/build.ps1 构建。

CXX      ?= clang++
CXXFLAGS ?= -std=c++17 -O2 -Wall -Wextra -fobjc-arc
FRAMEWORKS = -framework Cocoa -framework CoreGraphics -framework QuartzCore
PYTHON   ?= python3

APP       = WindowGardener.app
CONTENTS  = $(APP)/Contents
MACOSX    = $(CONTENTS)/MacOS
RESOURCES = $(CONTENTS)/Resources
TARGET    = $(MACOSX)/WindowGardener
STAMP     = $(RESOURCES)/.assets-ready

SOURCE_FILES = src/main.mm src/core.cpp src/garden.cpp src/image.cpp
ASSET_FILES  = $(wildcard ../art/sprites/idle/*.png) \
               $(wildcard ../art/sprites/crawl/*.png) \
               $(wildcard ../art/sprites/water/*.png) \
               $(wildcard ../art/moves/fall/*.png) \
               $(wildcard ../art/plants/*.png)

all: $(TARGET)

$(TARGET): $(SOURCE_FILES) src/core.h src/image.h ../src/stb_image.h $(STAMP) Info.plist | $(MACOSX)
	$(CXX) $(CXXFLAGS) $(SOURCE_FILES) -I../src -Isrc $(FRAMEWORKS) -o $@
	cp Info.plist $(CONTENTS)/Info.plist

$(STAMP): tools/copy_assets.py $(ASSET_FILES) | $(RESOURCES)
	$(PYTHON) tools/copy_assets.py $(RESOURCES)
	touch $@

$(MACOSX) $(RESOURCES):
	mkdir -p $@

run: all
	open $(APP)

clean:
	rm -rf $(APP)

.PHONY: all run clean

#import <Cocoa/Cocoa.h>
#import <CoreGraphics/CoreGraphics.h>
#import <CoreGraphics/CGDirectDisplay.h>
#import <CoreGraphics/CGWindow.h>
#import <QuartzCore/QuartzCore.h>

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <map>
#include <string>
#include <unistd.h>

#include "core.h"
#include "image.h"

// 平台层：把猫和花园画在别的窗口上沿，不碰 Windows 版源码。
// 坐标约定见 core.h：内部 y 向下；与 AppKit 的转换只在 CGRectToNSRect() 做。
namespace {

NSWindow* g_window = nil;
NSWindow* g_gardenWindow = nil;
NSTimer* g_timer = nil;
NSStatusItem* g_status = nil;
std::map<std::string, yd::Bitmap> g_bitmaps;
std::map<std::string, CGImageRef> g_images;
yd::PetCore g_pet;
double g_lastTime = 0;
CGColorSpaceRef g_rgbSpace = nullptr;
CGColorRef g_dropColor = nullptr;
CGImageRef g_gardenImage = nullptr;
const double kScale = 0.26;       // 200px 帽檐归一到约 52pt，接近 Windows 默认大小
const double kPlantScale = 0.16;  // 200px 最高的植物归一到约 32pt
const double kGardenH = 72.0;     // 花园条高度（pt），够放下最高的花

CGFloat MainDisplayHeight() {
    return CGRectGetHeight(CGDisplayBounds(kCGDirectMainDisplay));
}

NSRect CGRectToNSRect(CGRect r) {
    return NSMakeRect(r.origin.x,
                      MainDisplayHeight() - CGRectGetMaxY(r),
                      r.size.width,
                      r.size.height);
}

std::string ResourcePath(const std::string& rel) {
    NSString* root = [[NSBundle mainBundle] resourcePath];
    NSString* full = [root stringByAppendingPathComponent:[NSString stringWithUTF8String:rel.c_str()]];
    return std::string([full fileSystemRepresentation]);
}

CGImageRef MakeCGImage(const yd::Bitmap& b) {
    if (b.empty() || !g_rgbSpace) return nullptr;
    CGContextRef ctx = CGBitmapContextCreate(const_cast<unsigned char*>(b.px.data()),
                                             static_cast<size_t>(b.w),
                                             static_cast<size_t>(b.h),
                                             8,
                                             static_cast<size_t>(b.w) * 4,
                                             g_rgbSpace,
                                             kCGBitmapByteOrder32Little | kCGImageAlphaPremultipliedFirst);
    CGImageRef img = nullptr;
    if (ctx) {
        img = CGBitmapContextCreateImage(ctx);
        CGContextRelease(ctx);
    }
    return img;
}

CGImageRef MakeMirroredCGImage(CGImageRef src, int w, int h) {
    if (!src || !g_rgbSpace || w <= 0 || h <= 0) return nullptr;
    CGContextRef ctx = CGBitmapContextCreate(nullptr,
                                             static_cast<size_t>(w),
                                             static_cast<size_t>(h),
                                             8,
                                             static_cast<size_t>(w) * 4,
                                             g_rgbSpace,
                                             kCGBitmapByteOrder32Little | kCGImageAlphaPremultipliedFirst);
    CGImageRef out = nullptr;
    if (ctx) {
        CGContextTranslateCTM(ctx, static_cast<CGFloat>(w), 0);
        CGContextScaleCTM(ctx, -1, 1);
        CGContextDrawImage(ctx, CGRectMake(0, 0, static_cast<CGFloat>(w), static_cast<CGFloat>(h)), src);
        out = CGBitmapContextCreateImage(ctx);
        CGContextRelease(ctx);
    }
    return out;
}

void LoadFrames() {
    // 精灵动作需要左右镜像；植物不镜像。
    const char* groups[] = { "sprites/idle", "sprites/crawl", "moves/fall", "sprites/water" };
    for (const char* group : groups) {
        for (int i = 1; i <= 8; ++i) {
            char name[96];
            std::snprintf(name, sizeof(name), "%s/f%02d.png", group, i);
            std::string key(name);
            std::string path = ResourcePath(key);
            if (access(path.c_str(), F_OK) != 0) break;
            yd::Bitmap bmp = yd::LoadPNG(path);
            if (bmp.empty()) break;
            CGImageRef img = MakeCGImage(bmp);
            if (!img) break;
            g_bitmaps[key] = std::move(bmp);
            g_images[key] = img;
            CGImageRef mirror = MakeMirroredCGImage(img, g_bitmaps[key].w, g_bitmaps[key].h);
            if (mirror) g_images[key + "#mirror"] = mirror;
        }
    }

    for (int i = 1; i <= yd::kFlowerCount * yd::kStageCount; ++i) {
        char name[64];
        std::snprintf(name, sizeof(name), "plants/p%d.png", i);
        std::string key(name);
        std::string path = ResourcePath(key);
        if (access(path.c_str(), F_OK) != 0) continue;
        yd::Bitmap bmp = yd::LoadPNG(path);
        if (bmp.empty()) continue;
        CGImageRef img = MakeCGImage(bmp);
        if (!img) continue;
        g_bitmaps[key] = std::move(bmp);
        g_images[key] = img;
    }
}

// 用 CGWindowList 取前台窗口顶沿。窗口 bounds/PID 免权限；标题需要屏幕录制权限，
// 所以第一阶段不读 kCGWindowName（和 Windows 版按窗口名分配花种不同）。
yd::Ledge FindLedge() {
    yd::Ledge ledge;
    pid_t front = [NSWorkspace sharedWorkspace].frontmostApplication.processIdentifier;
    if (front == getpid()) front = 0;

    CGRect best = CGRectZero;
    pid_t bestPid = 0;
    bool found = false;
    CFArrayRef raw = CGWindowListCopyWindowInfo(kCGWindowListOptionOnScreenOnly |
                                                kCGWindowListExcludeDesktopElements,
                                                kCGNullWindowID);
    if (raw) {
        for (NSDictionary* info in (__bridge NSArray*)raw) {
            NSNumber* layer = info[(__bridge id)kCGWindowLayer];
            NSNumber* owner = info[(__bridge id)kCGWindowOwnerPID];
            if (!layer || layer.integerValue != 0 || !owner) continue;
            pid_t pid = owner.intValue;
            if (pid == getpid()) continue;
            if (front != 0 && pid != front) continue;
            NSString* boundsText = info[(__bridge id)kCGWindowBounds];
            if (!boundsText) continue;
            // CGWindowBounds 字符串是 "{{x, y}, {w, h}}"；NSRectFromString 解析后
            // 数值仍是 CG 的左上原点坐标，这里只做类型搬运，不做 y 翻转。
            NSRect nsBounds = NSRectFromString(boundsText);
            CGRect r = CGRectMake(nsBounds.origin.x, nsBounds.origin.y,
                                  nsBounds.size.width, nsBounds.size.height);
            if (r.size.width < 140 || r.size.height < 40) continue;
            if (!found || r.size.width * r.size.height > best.size.width * best.size.height) {
                best = r;
                bestPid = pid;
                found = true;
            }
        }
        CFRelease(raw);
    }

    if (found) {
        ledge.valid = true;
        ledge.x0 = best.origin.x + 20;
        ledge.x1 = best.origin.x + best.size.width - 20;
        ledge.y = best.origin.y;
        // 花园按窗口身份存档；物种用 PID 取模模拟 Windows 的“按窗口招牌分配”。
        ledge.key = static_cast<unsigned>(bestPid);
        ledge.species = static_cast<int>(ledge.key % yd::kFlowerCount);
    } else {
        // 没有别的窗口：先趴菜单栏下沿，这样启动时也看得到猫。
        ledge.valid = true;
        ledge.x0 = 0;
        ledge.x1 = CGRectGetWidth(CGDisplayBounds(kCGDirectMainDisplay));
        ledge.y = 24;
        ledge.key = 0;
        ledge.species = 0;
    }
    return ledge;
}

// 花园窗口的 CG 上下文原点在左下、y 向上；核心里的世界坐标 y 向下，
// 所以花的底部直接放在 y=0，水滴的 y 用 ledge.y - worldY 转换。
void DrawGarden(CGContextRef ctx, const yd::Ledge& ledge) {
    const double W = ledge.x1 - ledge.x0;
    CGContextClearRect(ctx, CGRectMake(0, 0, static_cast<CGFloat>(W),
                                      static_cast<CGFloat>(kGardenH)));

    const yd::GardenCore& garden = g_pet.garden();
    for (const yd::Plant& p : garden.plants()) {
        const std::string key = yd::GardenCore::FrameName(p.sp, p.stage);
        auto it = g_images.find(key);
        if (it == g_images.end() || !it->second) continue;
        CGImageRef img = it->second;
        const double pop = 1.0 + 0.16 * p.pop;
        const double w = CGImageGetWidth(img) * kPlantScale * pop;
        const double h = CGImageGetHeight(img) * kPlantScale * pop;
        const double x = yd::PetCore::PlantX(ledge, p.u) - ledge.x0 - w / 2;
        CGRect rect = CGRectMake(static_cast<CGFloat>(x), static_cast<CGFloat>(p.yJit),
                                 static_cast<CGFloat>(w), static_cast<CGFloat>(h));
        CGContextDrawImage(ctx, rect, img);
        if (p.wet > 0.0) {
            CGContextSaveGState(ctx);
            CGContextClipToMask(ctx, rect, img);
            CGContextSetAlpha(ctx, static_cast<CGFloat>(p.wet * 0.4));
            CGContextSetFillColorWithColor(ctx, [NSColor whiteColor].CGColor);
            CGContextFillRect(ctx, rect);
            CGContextRestoreGState(ctx);
        }
    }

    if (!g_dropColor) return;
    CGContextSetFillColorWithColor(ctx, g_dropColor);
    for (const yd::WaterBit& b : g_pet.waterBits()) {
        const double r = b.splash ? 1.4 : 1.8;
        const double x = b.x - ledge.x0;
        const double y = ledge.y - b.y;
        if (y < -4 || y > kGardenH + 4) continue;
        CGContextFillEllipseInRect(ctx, CGRectMake(static_cast<CGFloat>(x - r),
                                                  static_cast<CGFloat>(y - r),
                                                  static_cast<CGFloat>(r * 2),
                                                  static_cast<CGFloat>(r * 2)));
    }
}

void UpdateGardenWindow(const yd::Ledge& ledge) {
    if (!g_gardenWindow || !g_rgbSpace || !ledge.valid) return;
    const double W = std::max(1.0, ledge.x1 - ledge.x0);
    CGRect cg = CGRectMake(ledge.x0, ledge.y - kGardenH, W, kGardenH);
    [g_gardenWindow setFrame:CGRectToNSRect(cg) display:NO];

    const size_t px = static_cast<size_t>(std::lround(W));
    const size_t py = static_cast<size_t>(std::lround(kGardenH));
    CGContextRef ctx = CGBitmapContextCreate(nullptr, px, py, 8, 0, g_rgbSpace,
                                             kCGBitmapByteOrder32Little | kCGImageAlphaPremultipliedFirst);
    if (!ctx) return;
    DrawGarden(ctx, ledge);
    CGImageRef img = CGBitmapContextCreateImage(ctx);
    CGContextRelease(ctx);
    if (!img) return;
    CALayer* layer = g_gardenWindow.contentView.layer;
    layer.contents = (__bridge id)img;
    if (g_gardenImage) CFRelease(g_gardenImage);
    g_gardenImage = img;
}

void TickCallback(NSTimer* timer) {
    (void)timer;
    const double now = [NSDate timeIntervalSinceReferenceDate];
    double dt = g_lastTime > 0 ? (now - g_lastTime) : 1.0 / 60.0;
    g_lastTime = now;
    dt = std::min(dt, 0.1);

    const yd::Ledge ledge = FindLedge();
    g_pet.Update(dt, ledge);
    UpdateGardenWindow(ledge);

    std::string key = g_pet.FrameName();
    if (g_pet.faceLeft()) key += "#mirror";
    auto bit = g_bitmaps.find(g_pet.FrameName());
    auto iit = g_images.find(key);
    if (bit == g_bitmaps.end() || iit == g_images.end() || !g_window) return;

    const yd::Bitmap& b = bit->second;
    CALayer* layer = g_window.contentView.layer;
    if (layer.contents != (__bridge id)iit->second) {
        layer.contents = (__bridge id)iit->second;
    }

    const yd::Point feet = g_pet.Feet();
    const double w = b.w * kScale;
    const double h = b.h * kScale;
    CGRect cg = CGRectMake(feet.x - w / 2, feet.y - h, w, h);
    [g_window setFrame:CGRectToNSRect(cg) display:NO];
}

void Setup() {
    g_rgbSpace = CGColorSpaceCreateDeviceRGB();
    const CGFloat dropRGBA[] = { 0.45, 0.75, 1.0, 0.85 };
    g_dropColor = CGColorCreate(g_rgbSpace, dropRGBA);
    LoadFrames();

    // 花园在下、猫在上；两个窗口都置顶且点透。
    g_gardenWindow = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, 10, 10)
                                                styleMask:NSWindowStyleMaskBorderless
                                                  backing:NSBackingStoreBuffered
                                                    defer:NO];
    g_gardenWindow.backgroundColor = NSColor.clearColor;
    g_gardenWindow.opaque = NO;
    g_gardenWindow.hasShadow = NO;
    g_gardenWindow.ignoresMouseEvents = YES;
    g_gardenWindow.level = kCGFloatingWindowLevel;
    g_gardenWindow.collectionBehavior = NSWindowCollectionBehaviorCanJoinAllSpaces |
                                        NSWindowCollectionBehaviorStationary |
                                        NSWindowCollectionBehaviorFullScreenAuxiliary;
    g_gardenWindow.contentView.wantsLayer = YES;
    g_gardenWindow.contentView.layer.contentsGravity = kCAGravityResize;
    [g_gardenWindow orderFrontRegardless];

    g_window = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, 10, 10)
                                           styleMask:NSWindowStyleMaskBorderless
                                             backing:NSBackingStoreBuffered
                                               defer:NO];
    g_window.backgroundColor = NSColor.clearColor;
    g_window.opaque = NO;
    g_window.hasShadow = NO;
    g_window.ignoresMouseEvents = YES;
    g_window.level = kCGFloatingWindowLevel + 1;
    g_window.collectionBehavior = NSWindowCollectionBehaviorCanJoinAllSpaces |
                                  NSWindowCollectionBehaviorStationary |
                                  NSWindowCollectionBehaviorFullScreenAuxiliary;
    g_window.contentView.wantsLayer = YES;
    g_window.contentView.layer.contentsGravity = kCAGravityResize;
    g_window.contentView.layer.contentsScale = g_window.backingScaleFactor;
    [g_window orderFrontRegardless];

    yd::Ledge first = FindLedge();
    g_pet.Reset((first.x0 + first.x1) / 2, first.y);
    g_pet.Update(0.0, first);  // 先按当前窗宽铺好这一排花
    UpdateGardenWindow(first);
    g_lastTime = 0;

    g_timer = [NSTimer timerWithTimeInterval:1.0 / 60.0
                                    repeats:YES
                                      block:^(NSTimer* t) { TickCallback(t); }];
    [[NSRunLoop mainRunLoop] addTimer:g_timer forMode:NSRunLoopCommonModes];

    g_status = [[NSStatusBar systemStatusBar] statusItemWithLength:NSVariableStatusItemLength];
    g_status.button.title = @"园丁";
    NSMenu* menu = [[NSMenu alloc] init];
    NSMenuItem* quit = [[NSMenuItem alloc] initWithTitle:@"退出"
                                                  action:@selector(terminate:)
                                           keyEquivalent:@"q"];
    quit.target = NSApp;
    [menu addItem:quit];
    g_status.menu = menu;
}

void Cleanup() {
    [g_timer invalidate];
    g_timer = nil;
    for (auto& entry : g_images) CFRelease(entry.second);
    g_images.clear();
    g_bitmaps.clear();
    if (g_gardenImage) {
        CFRelease(g_gardenImage);
        g_gardenImage = nullptr;
    }
    if (g_dropColor) {
        CGColorRelease(g_dropColor);
        g_dropColor = nullptr;
    }
    if (g_rgbSpace) {
        CGColorSpaceRelease(g_rgbSpace);
        g_rgbSpace = nullptr;
    }
}

}  // namespace

@interface YDAppDelegate : NSObject <NSApplicationDelegate>
@end

@implementation YDAppDelegate

- (void)applicationDidFinishLaunching:(NSNotification*)notification {
    (void)notification;
    Setup();
}

- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication*)application {
    (void)application;
    return NO;
}

- (void)applicationWillTerminate:(NSNotification*)notification {
    (void)notification;
    Cleanup();
}

@end

int main(int argc, const char* argv[]) {
    (void)argc;
    (void)argv;
    @autoreleasepool {
        NSApplication* app = [NSApplication sharedApplication];
        [app setActivationPolicy:NSApplicationActivationPolicyAccessory];
        YDAppDelegate* delegate = [[YDAppDelegate alloc] init];
        app.delegate = delegate;
        [app run];
    }
    return 0;
}

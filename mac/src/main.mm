#import <Cocoa/Cocoa.h>
#import <CoreGraphics/CoreGraphics.h>
#import <CoreGraphics/CGDirectDisplay.h>
#import <CoreGraphics/CGWindow.h>
#import <QuartzCore/QuartzCore.h>

#include <algorithm>
#include <cstdio>
#include <map>
#include <string>
#include <unistd.h>

#include "core.h"
#include "image.h"

// 第一阶段平台层：只负责“把猫画在别的窗口上沿”，不碰 Windows 版源码。
// 坐标约定见 core.h：内部 y 向下；与 AppKit 的转换只在 CGRectToNSRect() 做。
namespace {

NSWindow* g_window = nil;
NSTimer* g_timer = nil;
NSStatusItem* g_status = nil;
std::map<std::string, yd::Bitmap> g_bitmaps;
std::map<std::string, CGImageRef> g_images;
yd::PetCore g_pet;
double g_lastTime = 0;
const double kScale = 0.26;  // 200px 帽檐归一到约 52pt，接近 Windows 默认大小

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
    if (b.empty()) return nullptr;
    CGColorSpaceRef cs = CGColorSpaceCreateDeviceRGB();
    CGContextRef ctx = CGBitmapContextCreate(const_cast<unsigned char*>(b.px.data()),
                                             static_cast<size_t>(b.w),
                                             static_cast<size_t>(b.h),
                                             8,
                                             static_cast<size_t>(b.w) * 4,
                                             cs,
                                             kCGBitmapByteOrder32Little | kCGImageAlphaPremultipliedFirst);
    CGImageRef img = nullptr;
    if (ctx) {
        img = CGBitmapContextCreateImage(ctx);
        CGContextRelease(ctx);
    }
    CGColorSpaceRelease(cs);
    return img;
}

CGImageRef MakeMirroredCGImage(CGImageRef src, int w, int h) {
    if (!src || w <= 0 || h <= 0) return nullptr;
    CGColorSpaceRef cs = CGColorSpaceCreateDeviceRGB();
    CGContextRef ctx = CGBitmapContextCreate(nullptr,
                                             static_cast<size_t>(w),
                                             static_cast<size_t>(h),
                                             8,
                                             static_cast<size_t>(w) * 4,
                                             cs,
                                             kCGBitmapByteOrder32Little | kCGImageAlphaPremultipliedFirst);
    CGImageRef out = nullptr;
    if (ctx) {
        CGContextTranslateCTM(ctx, static_cast<CGFloat>(w), 0);
        CGContextScaleCTM(ctx, -1, 1);
        CGContextDrawImage(ctx, CGRectMake(0, 0, static_cast<CGFloat>(w), static_cast<CGFloat>(h)), src);
        out = CGBitmapContextCreateImage(ctx);
        CGContextRelease(ctx);
    }
    CGColorSpaceRelease(cs);
    return out;
}

void LoadFrames() {
    const char* groups[] = { "sprites/idle", "sprites/crawl", "moves/fall" };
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
}

// 用 CGWindowList 取前台窗口顶沿。窗口 bounds/PID 免权限；标题需要屏幕录制权限，
// 所以第一阶段不读 kCGWindowName（和 Windows 版按窗口名分配花种不同）。
yd::Ledge FindLedge() {
    yd::Ledge ledge;
    pid_t front = [NSWorkspace sharedWorkspace].frontmostApplication.processIdentifier;
    if (front == getpid()) front = 0;

    CGRect best = CGRectZero;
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
    } else {
        // 没有别的窗口：先趴菜单栏下沿，这样启动时也看得到猫。
        ledge.valid = true;
        ledge.x0 = 0;
        ledge.x1 = CGRectGetWidth(CGDisplayBounds(kCGDirectMainDisplay));
        ledge.y = 24;
    }
    return ledge;
}

void TickCallback(NSTimer* timer) {
    (void)timer;
    const double now = [NSDate timeIntervalSinceReferenceDate];
    double dt = g_lastTime > 0 ? (now - g_lastTime) : 1.0 / 60.0;
    g_lastTime = now;
    dt = std::min(dt, 0.1);

    g_pet.Update(dt, FindLedge());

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
    LoadFrames();

    g_window = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, 10, 10)
                                           styleMask:NSWindowStyleMaskBorderless
                                             backing:NSBackingStoreBuffered
                                               defer:NO];
    g_window.backgroundColor = NSColor.clearColor;
    g_window.opaque = NO;
    g_window.hasShadow = NO;
    g_window.ignoresMouseEvents = YES;
    g_window.level = kCGFloatingWindowLevel;
    g_window.collectionBehavior = NSWindowCollectionBehaviorCanJoinAllSpaces |
                                  NSWindowCollectionBehaviorStationary |
                                  NSWindowCollectionBehaviorFullScreenAuxiliary;
    g_window.contentView.wantsLayer = YES;
    g_window.contentView.layer.contentsGravity = kCAGravityResize;
    g_window.contentView.layer.contentsScale = g_window.backingScaleFactor;
    [g_window orderFrontRegardless];

    yd::Ledge first = FindLedge();
    g_pet.Reset((first.x0 + first.x1) / 2, first.y);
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

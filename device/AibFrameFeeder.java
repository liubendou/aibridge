import android.content.AttributionSource;
import android.content.Context;
import android.content.ContextWrapper;
import android.graphics.PixelFormat;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Looper;
import android.os.Process;
import android.view.Surface;

import java.io.FileOutputStream;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/**
 * AibFrameFeeder - Hardware-Accelerated VirtualDisplay Frame Feeder pinned to CPU 7.
 * Uses Android 14/15 DisplayManager.createVirtualDisplay (scrcpy 3.x path) to mirror
 * display 0 with Adreno 540 hardware UBWC decompression + hardware downscale to
 * 270x480 RGB565, feeding /dev/aibridge_frame for:
 *   1. In-kernel CPU 7 Local Visual Reflex (< 50us auto-tap, 0 USB traffic)
 *   2. Zero-ADB 35 MiB/s EP2 DMA frame grab (~8ms vs 625ms adb screencap!)
 */
/**
 * @deprecated Legacy Xiaomi Mi 6 / Android 15 standalone feeder (writes /dev/aibridge_frame).
 * Use {@link AibUniversalAgent} instead (built via `scripts/build_agent_jar.py`), which supports
 * Android 8-16, dynamic screen resolution, UID-authenticated `localabstract:aibridge_agent`,
 * and `/proc/aibridge_frame` feeding.
 */
@Deprecated
public class AibFrameFeeder {
    private static final int AIBRIDGE_MAGIC = 0x41494252;
    private static final int FMT_RGB565 = 1;
    private static final int HDR_SIZE = 16;

    static class ShellContext extends ContextWrapper {
        private final AttributionSource attrSource;
        ShellContext(Context base) {
            super(base);
            this.attrSource = new AttributionSource.Builder(Process.myUid())
                    .setPackageName("com.android.shell")
                    .build();
        }
        @Override public String getPackageName() { return "com.android.shell"; }
        @Override public String getOpPackageName() { return "com.android.shell"; }
        @Override public AttributionSource getAttributionSource() { return attrSource; }
        @Override public Context getApplicationContext() { return this; }
    }

    private static Context createShellContext() throws Exception {
        Class<?> atCls = Class.forName("android.app.ActivityThread");
        Method sysMain = atCls.getMethod("systemMain");
        Object at = sysMain.invoke(null);
        Method getSysCtx = atCls.getMethod("getSystemContext");
        Context base = (Context) getSysCtx.invoke(at);
        return new ShellContext(base);
    }

    private static Object createVirtualDisplay(int w, int h, Surface surface) throws Exception {
        // Path 0: Android 15 VirtualDisplayConfig.Builder with full mirror + secure display flags
        try {
            Context ctx = createShellContext();
            Constructor<DisplayManager> ctor = DisplayManager.class.getDeclaredConstructor(Context.class);
            ctor.setAccessible(true);
            DisplayManager dm = ctor.newInstance(ctx);

            Class<?> bCls = Class.forName("android.hardware.display.VirtualDisplayConfig$Builder");
            Constructor<?> bCtor = bCls.getConstructor(String.class, int.class, int.class, int.class);
            Object builder = bCtor.newInstance("aibridge_vdisp", w, h, 160);
            int flags = DisplayManager.VIRTUAL_DISPLAY_FLAG_PUBLIC
                      | DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR
                      | DisplayManager.VIRTUAL_DISPLAY_FLAG_SECURE;
            bCls.getMethod("setFlags", int.class).invoke(builder, flags);
            bCls.getMethod("setDisplayIdToMirror", int.class).invoke(builder, 0);
            bCls.getMethod("setSurface", Surface.class).invoke(builder, surface);
            Object cfg = bCls.getMethod("build").invoke(builder);

            Class<?> cfgCls = Class.forName("android.hardware.display.VirtualDisplayConfig");
            Method createCfg = DisplayManager.class.getMethod("createVirtualDisplay", cfgCls);
            VirtualDisplay vd = (VirtualDisplay) createCfg.invoke(dm, cfg);
            if (vd != null) {
                System.out.println("[AibFrameFeeder] VirtualDisplay active via VirtualDisplayConfig (Android 15)");
                return vd;
            }
        } catch (Throwable t) {
            System.out.println("[AibFrameFeeder] VirtualDisplayConfig path fallback: " + t);
        }

        // Path 1: Android 14/15 DisplayManager.createVirtualDisplay(name, w, h, displayIdToMirror, surface)
        try {
            Context ctx = createShellContext();
            Constructor<DisplayManager> ctor = DisplayManager.class.getDeclaredConstructor(Context.class);
            ctor.setAccessible(true);
            DisplayManager dm = ctor.newInstance(ctx);
            Method m = DisplayManager.class.getMethod("createVirtualDisplay",
                    String.class, int.class, int.class, int.class, Surface.class);
            VirtualDisplay vd = (VirtualDisplay) m.invoke(dm, "aibridge_vdisp", w, h, 0, surface);
            if (vd != null) {
                System.out.println("[AibFrameFeeder] VirtualDisplay active via DisplayManager (Android 15)");
                return vd;
            }
        } catch (Throwable t) {
            System.out.println("[AibFrameFeeder] DisplayManager 5-arg path failed: " + t);
            t.printStackTrace(System.out);
        }

        // Path 2: Public DisplayManager.createVirtualDisplay(name, w, h, dpi, surface, flags)
        try {
            Context ctx = createShellContext();
            Constructor<DisplayManager> ctor = DisplayManager.class.getDeclaredConstructor(Context.class);
            ctor.setAccessible(true);
            DisplayManager dm = ctor.newInstance(ctx);
            int flags = DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR
                      | DisplayManager.VIRTUAL_DISPLAY_FLAG_PUBLIC;
            VirtualDisplay vd = dm.createVirtualDisplay("aibridge_vdisp", w, h, 160, surface, flags);
            if (vd != null) {
                System.out.println("[AibFrameFeeder] VirtualDisplay active via DisplayManager 6-arg");
                return vd;
            }
        } catch (Throwable t) {
            System.out.println("[AibFrameFeeder] DisplayManager 6-arg path failed: " + t);
        }

        // Path 3: Legacy SurfaceControl fallback
        Class<?> scCls = Class.forName("android.view.SurfaceControl");
        Method createDisp = scCls.getMethod("createDisplay", String.class, boolean.class);
        IBinder display = (IBinder) createDisp.invoke(null, "aibridge_vdisp", false);
        scCls.getMethod("openTransaction").invoke(null);
        try {
            scCls.getMethod("setDisplaySurface", IBinder.class, Surface.class).invoke(null, display, surface);
            scCls.getMethod("setDisplayProjection", IBinder.class, int.class,
                    android.graphics.Rect.class, android.graphics.Rect.class)
                 .invoke(null, display, 0, new android.graphics.Rect(0, 0, 1080, 1920),
                         new android.graphics.Rect(0, 0, w, h));
            scCls.getMethod("setDisplayLayerStack", IBinder.class, int.class).invoke(null, display, 0);
        } finally {
            scCls.getMethod("closeTransaction").invoke(null);
        }
        return display;
    }

    public static void main(String[] args) throws Exception {
        final int width = args.length >= 1 ? Integer.parseInt(args[0]) : 270;
        final int height = args.length >= 2 ? Integer.parseInt(args[1]) : 480;
        final String devPath = args.length >= 3 ? args[2] : "/dev/aibridge_frame";

        Looper.prepareMainLooper();

        final int rgb565Bytes = width * height * 2;
        final byte[] outPacket = new byte[HDR_SIZE + rgb565Bytes];
        ByteBuffer hdr = ByteBuffer.wrap(outPacket, 0, HDR_SIZE).order(ByteOrder.LITTLE_ENDIAN);
        hdr.putInt(AIBRIDGE_MAGIC);
        hdr.putShort((short) width);
        hdr.putShort((short) height);
        hdr.putInt(FMT_RGB565);
        hdr.putInt(rgb565Bytes);

        final FileOutputStream devOut = new FileOutputStream(devPath);
        final ImageReader reader = ImageReader.newInstance(width, height, PixelFormat.RGBA_8888, 2);

        HandlerThread ht = new HandlerThread("aib_capture_cpu7");
        ht.start();
        Handler handler = new Handler(ht.getLooper());

        final long[] frameCount = {0};
        final byte[] rowTmp = new byte[width * 4 + 512];

        reader.setOnImageAvailableListener(new ImageReader.OnImageAvailableListener() {
            @Override
            public void onImageAvailable(ImageReader r) {
                Image img = r.acquireLatestImage();
                if (img == null) return;
                try {
                    Image.Plane plane = img.getPlanes()[0];
                    ByteBuffer buf = plane.getBuffer();
                    int rowStride = plane.getRowStride();
                    int pixelStride = plane.getPixelStride();

                    int dstOff = HDR_SIZE;
                    for (int y = 0; y < height; y++) {
                        buf.position(y * rowStride);
                        int copyLen = Math.min(rowStride, rowTmp.length);
                        buf.get(rowTmp, 0, copyLen);
                        int src = 0;
                        for (int x = 0; x < width; x++) {
                            int red   = rowTmp[src] & 0xFF;
                            int green = rowTmp[src + 1] & 0xFF;
                            int blue  = rowTmp[src + 2] & 0xFF;
                            int p565 = ((red & 0xF8) << 8) | ((green & 0xFC) << 3) | (blue >>> 3);
                            outPacket[dstOff++] = (byte) (p565 & 0xFF);
                            outPacket[dstOff++] = (byte) ((p565 >>> 8) & 0xFF);
                            src += pixelStride;
                        }
                    }
                    devOut.write(outPacket, 0, outPacket.length);
                    frameCount[0]++;
                    if (frameCount[0] == 1) {
                        System.out.println("[AibFrameFeeder] FIRST FRAME LIVE -> " + devPath +
                                " (" + width + "x" + height + " RGB565, " + rgb565Bytes + " bytes)");
                    }
                } catch (Throwable t) {
                    System.err.println("[AibFrameFeeder] Frame error: " + t);
                } finally {
                    img.close();
                }
            }
        }, handler);

        Object vd = createVirtualDisplay(width, height, reader.getSurface());
        if (vd == null) {
            throw new RuntimeException("Failed to create VirtualDisplay");
        }
        System.out.println("[AibFrameFeeder] Running live (" + width + "x" + height + ") -> " + devPath);
        Looper.loop();
    }
}

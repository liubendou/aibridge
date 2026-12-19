import android.content.Context;
import android.content.ContextWrapper;
import android.graphics.PixelFormat;
import android.graphics.Point;
import android.hardware.display.DisplayManager;
import android.hardware.display.VirtualDisplay;
import android.media.Image;
import android.media.ImageReader;
import android.net.Credentials;
import android.net.LocalServerSocket;
import android.net.LocalSocket;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Looper;
import android.os.Process;
import android.os.SystemClock;
import android.view.Display;
import android.view.InputDevice;
import android.view.InputEvent;
import android.view.KeyCharacterMap;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.Surface;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * AibUniversalAgent - Universal Architecture-Independent Android 8-16 AIBridge Engine.
 *
 * Works across Qualcomm Snapdragon, MediaTek Dimensity, Google Tensor, Samsung Exynos,
 * and x86_64 emulators on ANY screen resolution (720p, FHD+, 1.5K, 2K, foldables, tablets):
 *   - Tier 1 (Kernel Mode): Auto-detects /proc/aibridge_frame and feeds hardware RGB565 frames.
 *   - Tier 2 (Universal Root Mode) & Tier 3 (Unrooted Shell Mode):
 *     Exposes the exact AIBridge v5 binary wire protocol on 127.0.0.1:27183 (USB adb-forwarded),
 *     providing sub-millisecond ping, direct InputManager taps/500Hz Bezier swipes/2-finger pinch,
 *     adaptive resolution RGB565 frame capture (~8-12ms, 0B when unchanged), on-device RGB & 4x4
 *     spatial grid visual reflex with zero-polling async push events, fast file stat/push/pull,
 *     and (when rooted) /proc/<pid>/mem R/W + memory snapshot/rollback!
 */
public class AibUniversalAgent {
    private static final int AIBRIDGE_MAGIC = 0x41494252;
    private static final int PROTO_VER      = 5;
    private static final int ASYNC_SEQ      = 0xFFFFFFFF;
    private static final int HDR_SIZE       = 24;
    private static final int FMT_RGB565     = 1;

    private static final int OP_PING             = 0x0001;
    private static final int OP_PONG             = 0x0002;
    private static final int OP_SYS_INFO         = 0x0003;
    private static final int OP_AUTH             = 0x0004;
    private static final int OP_ASYNC_EVENT      = 0x00F0;
    private static final int OP_ERR              = 0x00FF;
    private static final int OP_INPUT_TOUCH      = 0x0101;
    private static final int OP_INPUT_KEY        = 0x0102;
    private static final int OP_INPUT_GESTURE    = 0x0103;
    private static final int OP_DISPLAY_SET_SIZE = 0x0104;
    private static final int OP_SNAP_CREATE      = 0x0301;
    private static final int OP_SNAP_RESTORE     = 0x0302;
    private static final int OP_SNAP_DROP        = 0x0303;
    private static final int OP_MEM_READ         = 0x0401;
    private static final int OP_MEM_WRITE        = 0x0402;
    private static final int OP_MEM_PATCH_EXEC   = 0x0403;
    private static final int OP_FS_STAT          = 0x0503;
    private static final int OP_FS_TCP_PUSH      = 0x0520;
    private static final int OP_FS_TCP_PULL      = 0x0521;
    private static final int OP_FRAME_GRAB       = 0x0701;
    private static final int OP_REFLEX_ARM       = 0x0702;
    private static final int OP_REFLEX_STATUS    = 0x0703;
    private static final int OP_REFLEX_CAP_TMPL  = 0x0704;

    private static final int ASYNC_REFLEX_HIT    = 1;
    private static final int ASYNC_GESTURE_DONE  = 3;

    // Auto-detected display & scaled frame geometry
    private static volatile int realScreenW = 1080;
    private static volatile int realScreenH = 1920;
    private static volatile int frameW = 270;
    private static volatile int frameH = 480;

    // Strong reference preventing GC from finalizing/releasing the VirtualDisplay
    @SuppressWarnings("unused")
    private static volatile Object heldVirtualDisplay = null;
    private static volatile String frameCaptureError = "";
    private static volatile boolean loggedFrameError = false;
    private static volatile boolean inputBlockedByOem = false;
    private static volatile byte[] requiredAuthToken = null;

    // Shared latest RGB565 frame buffer
    private static final Object frameLock = new Object();
    private static byte[] latestRgb565 = null;
    private static long frameSeq = 0;
    private static long frameTsNs = 0;

    // On-device Visual Reflex state
    private static int reflexMode = 0;
    private static int rX, rY, rW, rH;
    private static int rTr, rTg, rTb, rTol, rTapX = -1, rTapY = -1, rFlags = 0;
    private static final byte[] rGridTmpl = new byte[32];
    private static boolean rArmed = false, rTriggered = false, rHaveBase = false;
    private static int rScanned = 0, rLastR = 0, rLastG = 0, rLastB = 0, rLastMad = 0;
    private static int rBaseR = 0, rBaseG = 0, rBaseB = 0;
    private static long rTriggerTsNs = 0;

    // Active TCP client output stream for zero-polling async event push
    private static final Object pushLock = new Object();
    private static volatile OutputStream activeOut = null;

    // Direct Android InputManager reflection handle (0 shell forks!)
    private static Object inputMgrObj = null;
    private static Method injectInputMethod = null;
    private static long touchDownTime = 0;

    // Userspace root process snapshots (Tier 2 fallback when kernel CoW isn't flashed)
    private static final Map<Integer, List<MemChunk>> snapSlots = new HashMap<>();
    static class MemChunk {
        final long addr;
        final byte[] data;
        MemChunk(long addr, byte[] data) { this.addr = addr; this.data = data; }
    }

    // Separate API 31+ subclass so Android 8-11 (API 26-30) never resolves AttributionSource
    static class ShellContext extends ContextWrapper {
        ShellContext(Context base) {
            super(base);
        }
        @Override public String getPackageName() { return (Process.myUid() == 0) ? "android" : "com.android.shell"; }
        @Override public String getOpPackageName() { return getPackageName(); }
        @Override public Context getApplicationContext() { return this; }
    }

    static class ShellContextApi31 extends ShellContext {
        private final android.content.AttributionSource attrSource;
        ShellContextApi31(Context base) {
            super(base);
            this.attrSource = new android.content.AttributionSource.Builder(Process.myUid())
                    .setPackageName(getPackageName())
                    .build();
        }
        @Override public android.content.AttributionSource getAttributionSource() { return attrSource; }
    }

    private static Context createAgentContext() throws Exception {
        Class<?> atCls = Class.forName("android.app.ActivityThread");
        Object at = atCls.getMethod("systemMain").invoke(null);
        Context base = (Context) atCls.getMethod("getSystemContext").invoke(at);
        if (Build.VERSION.SDK_INT >= 31) {
            return new ShellContextApi31(base);
        }
        return new ShellContext(base);
    }

    private static void initInputManager() {
        try {
            Class<?> imCls = null;
            try {
                imCls = Class.forName("android.hardware.input.InputManagerGlobal");
            } catch (ClassNotFoundException ignored) {
                imCls = Class.forName("android.hardware.input.InputManager");
            }
            inputMgrObj = imCls.getMethod("getInstance").invoke(null);
            injectInputMethod = imCls.getMethod("injectInputEvent", InputEvent.class, int.class);
        } catch (Throwable t) {
            System.err.println("[AibUniversalAgent] InputManager init warning: " + t);
        }
    }

    private static int classifyInvokeError(Throwable t) {
        Throwable cur = t;
        while (cur != null) {
            if (cur instanceof SecurityException) return -13; // -EACCES
            cur = cur.getCause();
        }
        return -1; // -EPERM
    }

    private static int injectTouch(int action, float x, float y) {
        if (inputMgrObj == null || injectInputMethod == null) return -13;
        long now = SystemClock.uptimeMillis();
        int motionAction;
        if (action == 1) {
            touchDownTime = now;
            motionAction = MotionEvent.ACTION_DOWN;
        } else if (action == 2) {
            if (touchDownTime == 0) touchDownTime = now;
            motionAction = MotionEvent.ACTION_MOVE;
        } else {
            if (touchDownTime == 0) touchDownTime = now;
            motionAction = MotionEvent.ACTION_UP;
        }
        MotionEvent ev = MotionEvent.obtain(touchDownTime, now, motionAction, x, y, 0);
        ev.setSource(InputDevice.SOURCE_TOUCHSCREEN);
        try {
            Object ok = injectInputMethod.invoke(inputMgrObj, ev, 0);
            if (ok instanceof Boolean && !((Boolean) ok)) {
                inputBlockedByOem = true;
                return -13;
            }
            return 0;
        } catch (Throwable t) {
            int rc = classifyInvokeError(t);
            if (rc == -13) inputBlockedByOem = true;
            return rc;
        } finally {
            ev.recycle();
        }
    }

    private static void injectTwoFinger(int action, long downTime, float x0, float y0, float x1, float y1) {
        if (inputMgrObj == null || injectInputMethod == null) return;
        long now = SystemClock.uptimeMillis();
        MotionEvent.PointerProperties[] props = new MotionEvent.PointerProperties[2];
        MotionEvent.PointerCoords[] coords = new MotionEvent.PointerCoords[2];
        for (int i = 0; i < 2; i++) {
            props[i] = new MotionEvent.PointerProperties();
            props[i].id = i;
            props[i].toolType = MotionEvent.TOOL_TYPE_FINGER;
            coords[i] = new MotionEvent.PointerCoords();
            coords[i].pressure = 1.0f;
            coords[i].size = 1.0f;
        }
        coords[0].x = x0; coords[0].y = y0;
        coords[1].x = x1; coords[1].y = y1;
        MotionEvent ev = MotionEvent.obtain(downTime, now, action, 2, props, coords, 0, 0, 1.0f, 1.0f, 0, 0, InputDevice.SOURCE_TOUCHSCREEN, 0);
        try {
            injectInputMethod.invoke(inputMgrObj, ev, 0);
        } catch (Throwable ignored) {
        } finally {
            ev.recycle();
        }
    }

    private static int injectKey(int keyCode, int value) {
        if (inputMgrObj == null || injectInputMethod == null) return -13;
        long now = SystemClock.uptimeMillis();
        int act = (value != 0) ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP;
        KeyEvent ev = new KeyEvent(now, now, act, keyCode, 0, 0, KeyCharacterMap.VIRTUAL_KEYBOARD, 0, 0, InputDevice.SOURCE_KEYBOARD);
        try {
            Object ok = injectInputMethod.invoke(inputMgrObj, ev, 0);
            if (ok instanceof Boolean && !((Boolean) ok)) return -13;
            return 0;
        } catch (Throwable t) {
            return classifyInvokeError(t);
        }
    }

    private static void runGestureAsync(final int mode, final int durMs, final int ivUs, final int holdMs,
                                        final int x0, final int y0, final int cx, final int cy,
                                        final int x1, final int y1, final int x2, final int y2) {
        new Thread(() -> {
            long tStartNs = System.nanoTime();
            long durNs = Math.max(8, durMs) * 1_000_000L;
            long holdNs = Math.max(0, holdMs) * 1_000_000L;
            long stepMs = Math.max(2, ivUs / 1000);
            long downTime = SystemClock.uptimeMillis();
            boolean first = true;
            try {
                while (true) {
                    long el = System.nanoTime() - tStartNs;
                    if (el >= durNs + holdNs) break;
                    double t = (el >= durNs) ? 1.0 : ((double) el / (double) durNs);
                    double s = t * t * (3.0 - 2.0 * t);
                    if (mode == 2) {
                        float f0x = (float) (x0 + (x1 - x0) * s);
                        float f0y = (float) (y0 + (y1 - y0) * s);
                        float f1x = (float) (cx + (x2 - cx) * s);
                        float f1y = (float) (cy + (y2 - cy) * s);
                        if (first) {
                            injectTouch(1, f0x, f0y);
                            downTime = touchDownTime;
                            injectTwoFinger(MotionEvent.ACTION_POINTER_DOWN | (1 << MotionEvent.ACTION_POINTER_INDEX_SHIFT),
                                    downTime, f0x, f0y, f1x, f1y);
                            first = false;
                        } else {
                            injectTwoFinger(MotionEvent.ACTION_MOVE, downTime, f0x, f0y, f1x, f1y);
                        }
                    } else {
                        double inv = 1.0 - s;
                        float bx = (float) (inv * inv * x0 + 2 * inv * s * cx + s * s * x1);
                        float by = (float) (inv * inv * y0 + 2 * inv * s * cy + s * s * y1);
                        injectTouch(first ? 1 : 2, bx, by);
                        first = false;
                    }
                    Thread.sleep(stepMs);
                }
                if (mode == 2) {
                    injectTwoFinger(MotionEvent.ACTION_POINTER_UP | (1 << MotionEvent.ACTION_POINTER_INDEX_SHIFT),
                            downTime, x1, y1, x2, y2);
                    injectTouch(0, x1, y1);
                } else {
                    injectTouch(0, x1, y1);
                }
            } catch (Throwable ignored) {}
            pushAsyncEvent(ASYNC_GESTURE_DONE, 0, mode, System.nanoTime() - tStartNs, "gesture_done");
        }, "aib_gesture").start();
    }

    private static boolean computeRoiGridLocked(int rx, int ry, int rw, int rh, byte[] outGrid, int[] outRgb) {
        if (latestRgb565 == null || frameW <= 0 || frameH <= 0) return false;
        int x0 = Math.min(Math.max(rx, 0), frameW - 1);
        int y0 = Math.min(Math.max(ry, 0), frameH - 1);
        int x1 = Math.min(x0 + Math.max(rw, 4), frameW);
        int y1 = Math.min(y0 + Math.max(rh, 4), frameH);
        int w = Math.max(1, x1 - x0);
        int h = Math.max(1, y1 - y0);
        long totR = 0, totG = 0, totB = 0, totCnt = 0;

        for (int gy = 0; gy < 4; gy++) {
            int cy0 = y0 + (gy * h) / 4;
            int cy1 = Math.min(frameH, Math.max(cy0 + 1, y0 + ((gy + 1) * h) / 4));
            for (int gx = 0; gx < 4; gx++) {
                int cx0 = x0 + (gx * w) / 4;
                int cx1 = Math.min(frameW, Math.max(cx0 + 1, x0 + ((gx + 1) * w) / 4));
                long sr = 0, sg = 0, sb = 0;
                int cnt = 0;
                for (int y = cy0; y < cy1; y++) {
                    int rowOff = y * frameW * 2;
                    for (int x = cx0; x < cx1; x++) {
                        int off = rowOff + x * 2;
                        int p = (latestRgb565[off] & 0xFF) | ((latestRgb565[off + 1] & 0xFF) << 8);
                        sr += ((p >>> 11) & 0x1F) << 3;
                        sg += ((p >>> 5) & 0x3F) << 2;
                        sb += (p & 0x1F) << 3;
                        cnt++;
                    }
                }
                int idx = (gy * 4 + gx) * 2;
                if (cnt > 0) {
                    int r = (int) (sr / cnt), g = (int) (sg / cnt), b = (int) (sb / cnt);
                    int luma = Math.min(255, (r * 77 + g * 150 + b * 29) >>> 8);
                    int chroma = Math.max(0, Math.min(255, 128 + (r - b) / 2));
                    outGrid[idx] = (byte) luma;
                    outGrid[idx + 1] = (byte) chroma;
                    totR += sr; totG += sg; totB += sb; totCnt += cnt;
                }
            }
        }
        if (totCnt == 0) return false;
        outRgb[0] = (int) (totR / totCnt);
        outRgb[1] = (int) (totG / totCnt);
        outRgb[2] = (int) (totB / totCnt);
        return true;
    }

    static class ReflexAction {
        final int tapX, tapY;
        final boolean asyncPush;
        final long seq;
        final int mad, r, g, b;
        ReflexAction(int tapX, int tapY, boolean asyncPush, long seq, int mad, int r, int g, int b) {
            this.tapX = tapX; this.tapY = tapY; this.asyncPush = asyncPush;
            this.seq = seq; this.mad = mad; this.r = r; this.g = g; this.b = b;
        }
        void dispatch() {
            if (tapX >= 0 && tapY >= 0) {
                injectTouch(1, tapX, tapY);
                injectTouch(0, tapX, tapY);
            }
            if (asyncPush) {
                pushAsyncEvent(ASYNC_REFLEX_HIT, 0, seq, mad,
                        "rgb=(" + r + "," + g + "," + b + ") tap=(" + tapX + "," + tapY + ")");
            }
        }
    }

    private static ReflexAction evalReflexLocked() {
        if (!rArmed || reflexMode == 0) return null;
        byte[] grid = new byte[32];
        int[] rgb = new int[3];
        if (!computeRoiGridLocked(rX, rY, rW, rH, grid, rgb)) return null;
        rScanned++;
        rLastR = rgb[0]; rLastG = rgb[1]; rLastB = rgb[2];
        boolean hit = false;
        if (reflexMode == 1) {
            if (Math.abs(rLastR - rTr) <= rTol && Math.abs(rLastG - rTg) <= rTol && Math.abs(rLastB - rTb) <= rTol)
                hit = true;
        } else if (reflexMode == 2) {
            if (!rHaveBase) {
                rBaseR = rLastR; rBaseG = rLastG; rBaseB = rLastB; rHaveBase = true;
            } else if (Math.abs(rLastR - rBaseR) > rTol || Math.abs(rLastG - rBaseG) > rTol || Math.abs(rLastB - rBaseB) > rTol) {
                hit = true;
            }
        } else if (reflexMode == 3) {
            int sum = 0;
            for (int i = 0; i < 32; i++) sum += Math.abs((grid[i] & 0xFF) - (rGridTmpl[i] & 0xFF));
            rLastMad = sum / 32;
            if (rLastMad <= rTol) hit = true;
        }
        if (hit) {
            rTriggered = true;
            rTriggerTsNs = System.nanoTime();
            if ((rFlags & 1) != 0) rArmed = false;
            return new ReflexAction(rTapX, rTapY, (rFlags & 2) != 0, frameSeq, rLastMad, rLastR, rLastG, rLastB);
        }
        return null;
    }

    private static void sendFrame(OutputStream out, int opcode, int seq, byte[] payload) throws IOException {
        int plen = (payload == null) ? 0 : payload.length;
        ByteBuffer hdr = ByteBuffer.allocate(HDR_SIZE).order(ByteOrder.LITTLE_ENDIAN);
        hdr.putInt(AIBRIDGE_MAGIC);
        hdr.putShort((short) PROTO_VER);
        hdr.putShort((short) opcode);
        hdr.putInt(seq);
        hdr.putInt(plen);
        hdr.putLong(System.nanoTime());
        synchronized (pushLock) {
            out.write(hdr.array());
            if (plen > 0) out.write(payload);
            out.flush();
        }
    }

    private static void pushAsyncEvent(int etype, int pid, long v0, long v1, String detail) {
        OutputStream out = activeOut;
        if (out == null) return;
        ByteBuffer bb = ByteBuffer.allocate(64).order(ByteOrder.LITTLE_ENDIAN);
        bb.putInt(etype);
        bb.putInt(pid);
        bb.putLong(v0);
        bb.putLong(v1);
        byte[] db = detail.getBytes(StandardCharsets.UTF_8);
        bb.put(db, 0, Math.min(db.length, 39));
        try {
            sendFrame(out, OP_ASYNC_EVENT, ASYNC_SEQ, bb.array());
        } catch (IOException ignored) {}
    }

    private static void sendErr(OutputStream out, int seq, int origOp, int errCode) throws IOException {
        ByteBuffer bb = ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN);
        bb.putInt(errCode);
        bb.putInt(origOp);
        sendFrame(out, OP_ERR, seq, bb.array());
    }

    private static String readCStr(byte[] arr, int off, int maxLen) {
        int end = off;
        int lim = Math.min(arr.length, off + maxLen);
        while (end < lim && arr[end] != 0) end++;
        return new String(arr, off, end - off, StandardCharsets.UTF_8);
    }

    /** Strip ARM64 TBI top-byte tag so RandomAccessFile.seek() accepts Android 11+ Scudo/MTE pointers. */
    private static long untagAddr(long addr) {
        return addr & 0x00FFFFFFFFFFFFFFL;
    }

    private static void handleStreams(InputStream rawIn, OutputStream rawOut, boolean preAuthenticated, java.io.Closeable closable) {
        OutputStream out = null;
        try {
            DataInputStream in = new DataInputStream(new BufferedInputStream(rawIn, 65536));
            out = new BufferedOutputStream(rawOut, 65536);
            boolean authed = preAuthenticated || (requiredAuthToken == null);
            synchronized (pushLock) {
                if (authed) activeOut = out;
            }
            byte[] hdrBytes = new byte[HDR_SIZE];

            while (true) {
                in.readFully(hdrBytes);
                ByteBuffer hb = ByteBuffer.wrap(hdrBytes).order(ByteOrder.LITTLE_ENDIAN);
                int magic = hb.getInt();
                hb.getShort(); // version
                int op = hb.getShort() & 0xFFFF;
                int seq = hb.getInt();
                int plen = hb.getInt();
                hb.getLong(); // ts
                if (magic != AIBRIDGE_MAGIC || plen < 0 || plen > 64 * 1024 * 1024) break;
                byte[] body = new byte[plen];
                if (plen > 0) in.readFully(body);
                if (!authed) {
                    if (op == OP_AUTH && requiredAuthToken != null && MessageDigest.isEqual(body, requiredAuthToken)) {
                        authed = true;
                        synchronized (pushLock) { activeOut = out; }
                        sendFrame(out, OP_PONG, seq, null);
                        continue;
                    }
                    sendErr(out, seq, op, -13);
                    break;
                }
                ByteBuffer bb = ByteBuffer.wrap(body).order(ByteOrder.LITTLE_ENDIAN);

                switch (op) {
                    case OP_AUTH:
                        sendFrame(out, OP_PONG, seq, null);
                        break;

                    case OP_PING:
                        sendFrame(out, OP_PONG, seq, body);
                        break;

                    case OP_SYS_INFO: {
                        int cpus = Runtime.getRuntime().availableProcessors();
                        int feat = (Process.myUid() == 0) ? 0x2FF : 0x20F; /* bit9=UniversalAgent */
                        if (heldVirtualDisplay != null) feat |= 0x400; /* bit10=VirtualDisplay frame capture active */
                        ByteBuffer rep = ByteBuffer.allocate(24).order(ByteOrder.LITTLE_ENDIAN);
                        rep.putInt(Math.max(0, cpus - 1));
                        rep.putInt(cpus);
                        rep.putInt(0); /* time_active_slots (N/A in userspace agent) */
                        rep.putInt(feat);
                        rep.putLong(SystemClock.elapsedRealtimeNanos());
                        sendFrame(out, OP_SYS_INFO, seq, rep.array());
                        break;
                    }

                    case OP_DISPLAY_SET_SIZE: {
                        if (plen >= 8) {
                            int nw = bb.getInt(), nh = bb.getInt();
                            if (nw >= 64 && nh >= 64) { realScreenW = nw; realScreenH = nh; }
                        }
                        ByteBuffer rep = ByteBuffer.allocate(16).order(ByteOrder.LITTLE_ENDIAN);
                        rep.putInt(realScreenW).putInt(realScreenH).putInt(frameW).putInt(frameH);
                        sendFrame(out, OP_DISPLAY_SET_SIZE, seq, rep.array());
                        break;
                    }

                    case OP_INPUT_TOUCH: {
                        if (plen < 12) { sendErr(out, seq, op, -22); break; }
                        bb.get(); // slot
                        int act = bb.get() & 0xFF;
                        bb.getShort(); // pressure
                        int x = bb.getInt();
                        int y = bb.getInt();
                        int rc = injectTouch(act, x, y);
                        if (rc != 0) sendErr(out, seq, op, rc);
                        else sendFrame(out, OP_PONG, seq, null);
                        break;
                    }

                    case OP_INPUT_KEY: {
                        if (plen < 4) { sendErr(out, seq, op, -22); break; }
                        int code = bb.getShort() & 0xFFFF;
                        int val = bb.getShort() & 0xFFFF;
                        int rc = injectKey(code, val);
                        if (rc != 0) sendErr(out, seq, op, rc);
                        else sendFrame(out, OP_PONG, seq, null);
                        break;
                    }

                    case OP_INPUT_GESTURE: {
                        if (plen < 40) { sendErr(out, seq, op, -22); break; }
                        if (inputMgrObj == null || injectInputMethod == null || inputBlockedByOem) { sendErr(out, seq, op, -13); break; }
                        int mode = bb.get() & 0xFF;
                        bb.get();
                        int dur = bb.getShort() & 0xFFFF;
                        int iv = bb.getShort() & 0xFFFF;
                        int hold = bb.getShort() & 0xFFFF;
                        int gx0 = bb.getInt(), gy0 = bb.getInt();
                        int gcx = bb.getInt(), gcy = bb.getInt();
                        int gx1 = bb.getInt(), gy1 = bb.getInt();
                        int gx2 = bb.getInt(), gy2 = bb.getInt();
                        runGestureAsync(mode, dur, iv > 0 ? iv : 2000, hold, gx0, gy0, gcx, gcy, gx1, gy1, gx2, gy2);
                        sendFrame(out, OP_PONG, seq, null);
                        break;
                    }

                    case OP_FRAME_GRAB: {
                        if (heldVirtualDisplay == null && latestRgb565 == null) {
                            sendErr(out, seq, op, -38); /* -ENOSYS: ROM restricted VirtualDisplay; use screencap */
                            break;
                        }
                        long lastSeq = (plen >= 8) ? bb.getLong() : 0;
                        byte[] pix = null;
                        int fw, fh;
                        long fseq, fts;
                        synchronized (frameLock) {
                            fw = frameW; fh = frameH; fseq = frameSeq; fts = frameTsNs;
                            if (latestRgb565 != null && (lastSeq == 0 || fseq != lastSeq)) {
                                pix = latestRgb565.clone();
                            }
                        }
                        int changed = (pix != null) ? 1 : 0;
                        int blen = (pix != null) ? pix.length : 0;
                        ByteBuffer rep = ByteBuffer.allocate(36 + blen).order(ByteOrder.LITTLE_ENDIAN);
                        rep.putShort((short) fw).putShort((short) fh).putInt(FMT_RGB565)
                           .putInt(blen).putInt(changed).putLong(fseq).putLong(fseq).putLong(fts);
                        if (pix != null) rep.put(pix);
                        sendFrame(out, OP_FRAME_GRAB, seq, rep.array());
                        break;
                    }

                    case OP_REFLEX_CAP_TMPL: {
                        int rx = bb.getShort() & 0xFFFF, ry = bb.getShort() & 0xFFFF;
                        int rw = bb.getShort() & 0xFFFF, rh = bb.getShort() & 0xFFFF;
                        byte[] g = new byte[32]; int[] rgb = new int[3];
                        boolean ok;
                        synchronized (frameLock) { ok = computeRoiGridLocked(rx, ry, rw, rh, g, rgb); }
                        ByteBuffer rep = ByteBuffer.allocate(36).order(ByteOrder.LITTLE_ENDIAN);
                        rep.put(g).put((byte) rgb[0]).put((byte) rgb[1]).put((byte) rgb[2]).put((byte) (ok ? 1 : 0));
                        sendFrame(out, OP_REFLEX_CAP_TMPL, seq, rep.array());
                        break;
                    }

                    case OP_REFLEX_ARM: {
                        if (plen < 28) { sendErr(out, seq, op, -22); break; }
                        ReflexAction hitAction = null;
                        synchronized (frameLock) {
                            reflexMode = bb.getInt();
                            rX = bb.getShort() & 0xFFFF; rY = bb.getShort() & 0xFFFF;
                            rW = bb.getShort() & 0xFFFF; rH = bb.getShort() & 0xFFFF;
                            rTr = bb.get() & 0xFF; rTg = bb.get() & 0xFF; rTb = bb.get() & 0xFF; rTol = bb.get() & 0xFF;
                            rTapX = bb.getInt(); rTapY = bb.getInt();
                            rFlags = bb.getInt();
                            if (bb.remaining() >= 32) bb.get(rGridTmpl);
                            rTriggered = false; rScanned = 0; rHaveBase = false; rLastMad = 0;
                            rArmed = (reflexMode != 0);
                            if (rArmed) hitAction = evalReflexLocked();
                        }
                        if (hitAction != null) hitAction.dispatch();
                        sendFrame(out, OP_PONG, seq, null);
                        break;
                    }

                    case OP_REFLEX_STATUS: {
                        ByteBuffer rep = ByteBuffer.allocate(40).order(ByteOrder.LITTLE_ENDIAN);
                        synchronized (frameLock) {
                            rep.putInt(rArmed ? 1 : 0).putInt(rTriggered ? 1 : 0).putInt(rScanned);
                            rep.put((byte) rLastR).put((byte) rLastG).put((byte) rLastB).put((byte) rLastMad);
                            rep.putLong(rTriggerTsNs).putLong(frameSeq).putLong(frameSeq);
                        }
                        sendFrame(out, OP_REFLEX_STATUS, seq, rep.array());
                        break;
                    }

                    case OP_FS_STAT: {
                        String path = readCStr(body, 0, 256);
                        File f = new File(path);
                        ByteBuffer rep = ByteBuffer.allocate(24).order(ByteOrder.LITTLE_ENDIAN);
                        if (f.exists()) {
                            rep.putLong(f.length()).putLong(f.lastModified() * 1_000_000L)
                               .putInt(f.canExecute() ? 0100755 : 0100644).putInt(1);
                        }
                        sendFrame(out, OP_FS_STAT, seq, rep.array());
                        break;
                    }

                    case OP_FS_TCP_PUSH: {
                        if (plen < 260) { sendErr(out, seq, op, -22); break; }
                        long t0 = System.nanoTime();
                        int mode = bb.getInt();
                        String path = readCStr(body, 4, 256);
                        int dataLen = plen - 260;
                        File f = new File(path);
                        if (f.getParentFile() != null) f.getParentFile().mkdirs();
                        try (FileOutputStream fos = new FileOutputStream(f)) {
                            if (dataLen > 0) fos.write(body, 260, dataLen);
                        }
                        if ((mode & 0111) != 0) f.setExecutable(true, false);
                        ByteBuffer rep = ByteBuffer.allocate(16).order(ByteOrder.LITTLE_ENDIAN);
                        rep.putLong(dataLen).putLong(System.nanoTime() - t0);
                        sendFrame(out, OP_FS_TCP_PUSH, seq, rep.array());
                        break;
                    }

                    case OP_FS_TCP_PULL: {
                        String path = readCStr(body, 0, 256);
                        File f = new File(path);
                        if (!f.exists()) { sendErr(out, seq, op, -2); break; }
                        long flen = f.length();
                        if (flen > 32L * 1024 * 1024) { sendErr(out, seq, op, -27); break; } // -EFBIG
                        byte[] data;
                        if (flen == 0) {
                            data = readSmallFile(path);
                        } else {
                            data = new byte[(int) flen];
                            try (FileInputStream fis = new FileInputStream(f)) {
                                int off = 0, n;
                                while (off < data.length && (n = fis.read(data, off, data.length - off)) > 0) off += n;
                                if (off < data.length) data = java.util.Arrays.copyOf(data, off);
                            }
                        }
                        sendFrame(out, OP_FS_TCP_PULL, seq, data);
                        break;
                    }

                    case OP_MEM_READ: {
                        if (plen < 16) { sendErr(out, seq, op, -22); break; }
                        int pid = bb.getInt(), len = bb.getInt();
                        long addr = untagAddr(bb.getLong());
                        if (len < 0) { sendErr(out, seq, op, -22); break; }
                        byte[] buf = new byte[Math.min(len, 4096)];
                        try (RandomAccessFile raf = new RandomAccessFile("/proc/" + pid + "/mem", "r")) {
                            raf.seek(addr);
                            int n = (buf.length > 0) ? raf.read(buf) : 0;
                            byte[] outBytes = (n <= 0) ? new byte[0] : (n < buf.length ? java.util.Arrays.copyOf(buf, n) : buf);
                            sendFrame(out, OP_MEM_READ, seq, outBytes);
                        } catch (Throwable e) {
                            sendErr(out, seq, op, -13);
                        }
                        break;
                    }

                    case OP_MEM_WRITE:
                    case OP_MEM_PATCH_EXEC: {
                        if (plen < 24) { sendErr(out, seq, op, -22); break; }
                        int pid = bb.getInt(), len = bb.getInt();
                        long addr = untagAddr(bb.getLong());
                        bb.getInt(); bb.getInt();
                        if (len < 0 || 24 + len > body.length) { sendErr(out, seq, op, -22); break; }
                        try (RandomAccessFile raf = new RandomAccessFile("/proc/" + pid + "/mem", "rw")) {
                            raf.seek(addr);
                            raf.write(body, 24, len);
                            ByteBuffer rep = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN);
                            rep.putInt(len);
                            sendFrame(out, op, seq, rep.array());
                        } catch (Throwable e) {
                            sendErr(out, seq, op, -13);
                        }
                        break;
                    }

                    case OP_SNAP_CREATE: {
                        if (plen < 8) { sendErr(out, seq, op, -22); break; }
                        long t0 = System.nanoTime();
                        int pid = bb.getInt(), sid = bb.getInt();
                        try {
                            List<MemChunk> chunks = new ArrayList<>();
                            int pages = 0;
                            byte[] mapsBytes = readSmallFile("/proc/" + pid + "/maps");
                            String[] lines = new String(mapsBytes, StandardCharsets.UTF_8).split("\n");
                            try (RandomAccessFile raf = new RandomAccessFile("/proc/" + pid + "/mem", "r")) {
                                for (String ln : lines) {
                                    if (!ln.contains("rw-p") || ln.contains("/dev/")) continue;
                                    String[] parts = ln.split("\\s+");
                                    String[] rng = parts[0].split("-");
                                    long s = untagAddr(Long.parseUnsignedLong(rng[0], 16));
                                    long e = untagAddr(Long.parseUnsignedLong(rng[1], 16));
                                    long sz = e - s;
                                    if (sz <= 0 || sz > 4 * 1024 * 1024) continue;
                                    byte[] d = new byte[(int) sz];
                                    raf.seek(s);
                                    int n = raf.read(d);
                                    if (n == sz) {
                                        chunks.add(new MemChunk(s, d));
                                        pages += (int) (sz / 4096);
                                    }
                                    if (pages >= 4096) break;
                                }
                            }
                            synchronized (snapSlots) { snapSlots.put(sid, chunks); }
                            ByteBuffer rep = ByteBuffer.allocate(24).order(ByteOrder.LITTLE_ENDIAN);
                            rep.putInt(sid).putInt(pages).putInt(1).putInt(pages).putLong(System.nanoTime() - t0);
                            sendFrame(out, OP_SNAP_CREATE, seq, rep.array());
                        } catch (Throwable e) {
                            sendErr(out, seq, op, -13);
                        }
                        break;
                    }

                    case OP_SNAP_RESTORE: {
                        if (plen < 8) { sendErr(out, seq, op, -22); break; }
                        long t0 = System.nanoTime();
                        int pid = bb.getInt(), sid = bb.getInt();
                        List<MemChunk> chunks;
                        synchronized (snapSlots) { chunks = snapSlots.get(sid); }
                        if (chunks == null) { sendErr(out, seq, op, -2); break; }
                        int pages = 0;
                        try (RandomAccessFile raf = new RandomAccessFile("/proc/" + pid + "/mem", "rw")) {
                            for (MemChunk mc : chunks) {
                                raf.seek(mc.addr);
                                raf.write(mc.data);
                                pages += mc.data.length / 4096;
                            }
                            ByteBuffer rep = ByteBuffer.allocate(24).order(ByteOrder.LITTLE_ENDIAN);
                            rep.putInt(sid).putInt(pages).putInt(0).putInt(pages).putLong(System.nanoTime() - t0);
                            sendFrame(out, OP_SNAP_RESTORE, seq, rep.array());
                        } catch (Throwable e) {
                            sendErr(out, seq, op, -13);
                        }
                        break;
                    }

                    case OP_SNAP_DROP: {
                        if (plen < 8) { sendErr(out, seq, op, -22); break; }
                        bb.getInt();
                        int sid = bb.getInt();
                        synchronized (snapSlots) { snapSlots.remove(sid); }
                        ByteBuffer rep = ByteBuffer.allocate(24).order(ByteOrder.LITTLE_ENDIAN);
                        sendFrame(out, OP_SNAP_DROP, seq, rep.array());
                        break;
                    }

                    default:
                        sendErr(out, seq, op, -38);
                        break;
                }
            }
        } catch (Throwable ignored) {
        } finally {
            synchronized (pushLock) {
                if (activeOut == out) activeOut = null;
            }
            try { closable.close(); } catch (Throwable ignored) {}
        }
    }

    private static byte[] readSmallFile(String path) throws IOException {
        try (FileInputStream fis = new FileInputStream(path);
             ByteArrayOutputStream bos = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192];
            int n;
            while ((n = fis.read(buf)) > 0) bos.write(buf, 0, n);
            return bos.toByteArray();
        }
    }

    private static Object createVirtualDisplay(DisplayManager dm, int w, int h, Surface surface) throws Exception {
        // Path 0: Android 14/15/16 VirtualDisplayConfig.Builder
        try {
            Class<?> bCls = Class.forName("android.hardware.display.VirtualDisplayConfig$Builder");
            Object builder = bCls.getConstructor(String.class, int.class, int.class, int.class)
                    .newInstance("aibridge_vdisp", w, h, 160);
            int flags = DisplayManager.VIRTUAL_DISPLAY_FLAG_PUBLIC
                      | DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR;
            if (Process.myUid() == 0) flags |= DisplayManager.VIRTUAL_DISPLAY_FLAG_SECURE;
            bCls.getMethod("setFlags", int.class).invoke(builder, flags);
            bCls.getMethod("setDisplayIdToMirror", int.class).invoke(builder, 0);
            bCls.getMethod("setSurface", Surface.class).invoke(builder, surface);
            Object cfg = bCls.getMethod("build").invoke(builder);
            Class<?> cfgCls = Class.forName("android.hardware.display.VirtualDisplayConfig");
            VirtualDisplay vd = (VirtualDisplay) DisplayManager.class
                    .getMethod("createVirtualDisplay", cfgCls).invoke(dm, cfg);
            if (vd != null) return vd;
        } catch (Throwable ignored) {}

        // Path 1: Android 14/15 5-arg mirror helper
        try {
            Method m = DisplayManager.class.getMethod("createVirtualDisplay",
                    String.class, int.class, int.class, int.class, Surface.class);
            VirtualDisplay vd = (VirtualDisplay) m.invoke(dm, "aibridge_vdisp", w, h, 0, surface);
            if (vd != null) return vd;
        } catch (Throwable ignored) {}

        // Path 2: Universal Android 8-13 DisplayManager 6-arg
        try {
            int flags = DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR
                      | DisplayManager.VIRTUAL_DISPLAY_FLAG_PUBLIC;
            VirtualDisplay vd = dm.createVirtualDisplay("aibridge_vdisp", w, h, 160, surface, flags);
            if (vd != null) return vd;
        } catch (Throwable ignored) {}

        // Path 3: Legacy SurfaceControl fallback
        Class<?> scCls = Class.forName("android.view.SurfaceControl");
        IBinder display = (IBinder) scCls.getMethod("createDisplay", String.class, boolean.class)
                .invoke(null, "aibridge_vdisp", Process.myUid() == 0);
        scCls.getMethod("openTransaction").invoke(null);
        try {
            scCls.getMethod("setDisplaySurface", IBinder.class, Surface.class).invoke(null, display, surface);
            scCls.getMethod("setDisplayProjection", IBinder.class, int.class,
                    android.graphics.Rect.class, android.graphics.Rect.class)
                 .invoke(null, display, 0, new android.graphics.Rect(0, 0, realScreenW, realScreenH),
                         new android.graphics.Rect(0, 0, w, h));
            scCls.getMethod("setDisplayLayerStack", IBinder.class, int.class).invoke(null, display, 0);
        } finally {
            scCls.getMethod("closeTransaction").invoke(null);
        }
        return display;
    }

    public static void main(String[] args) throws Exception {
        int targetW = (args.length >= 1) ? Integer.parseInt(args[0]) : 270;
        String bindSpec = (args.length >= 2) ? args[1] : "abstract:aibridge_agent";
        String kernelFramePath = (args.length >= 3) ? args[2] : "/proc/aibridge_frame";

        Looper.prepareMainLooper();
        initInputManager();

        // Frame capture is best-effort on unrooted stock ROMs: Android 14-16 OEM builds may restrict
        // VirtualDisplay mirroring for uid=2000; keep the control/input/FS server running regardless.
        try {
            Context ctx = createAgentContext();
            Constructor<DisplayManager> ctor = DisplayManager.class.getDeclaredConstructor(Context.class);
            ctor.setAccessible(true);
            DisplayManager dm = ctor.newInstance(ctx);

            // Auto-detect real display resolution on ANY phone / foldable / tablet!
            try {
                Display disp = dm.getDisplay(Display.DEFAULT_DISPLAY);
                if (disp != null) {
                    Point pt = new Point();
                    disp.getRealSize(pt);
                    if (pt.x >= 200 && pt.y >= 200) {
                        realScreenW = pt.x;
                        realScreenH = pt.y;
                    }
                }
            } catch (Throwable ignored) {}

            frameW = targetW;
            frameH = Math.max(16, (int) Math.round((double) targetW * realScreenH / Math.max(1, realScreenW)));
            frameH = (frameH + 1) & ~1; // keep even height for hardware scalers

            final int rgb565Bytes = frameW * frameH * 2;
            final byte[] kernelPacket = new byte[16 + rgb565Bytes];
            ByteBuffer kh = ByteBuffer.wrap(kernelPacket, 0, 16).order(ByteOrder.LITTLE_ENDIAN);
            kh.putInt(AIBRIDGE_MAGIC).putShort((short) frameW).putShort((short) frameH)
              .putInt(FMT_RGB565).putInt(rgb565Bytes);

            FileOutputStream tmpKOut = null;
            if (new File(kernelFramePath).exists()) {
                try { tmpKOut = new FileOutputStream(kernelFramePath); } catch (Throwable ignored) {}
            }
            final FileOutputStream kernelOut = tmpKOut;

            final ImageReader reader = ImageReader.newInstance(frameW, frameH, PixelFormat.RGBA_8888, 2);
            HandlerThread ht = new HandlerThread("aib_capture");
            ht.start();
            final byte[][] rowTmpHolder = new byte[][] { new byte[frameW * 4 + 512] };
            final byte[] frameScratch = new byte[rgb565Bytes];

            reader.setOnImageAvailableListener(r -> {
                Image img = r.acquireLatestImage();
                if (img == null) return;
                ReflexAction hitAction = null;
                try {
                    Image.Plane plane = img.getPlanes()[0];
                    ByteBuffer buf = plane.getBuffer();
                    int rowStride = plane.getRowStride();
                    int pixelStride = plane.getPixelStride();
                    int minRowBytes = (frameW - 1) * pixelStride + 3;
                    int wantTmp = Math.max(rowStride, minRowBytes);
                    if (rowTmpHolder[0].length < wantTmp) {
                        rowTmpHolder[0] = new byte[wantTmp];
                    }
                    byte[] rowTmp = rowTmpHolder[0];
                    int dst = 0;
                    for (int y = 0; y < frameH; y++) {
                        buf.position(y * rowStride);
                        int copyLen = Math.min(rowStride, buf.remaining());
                        if (copyLen < minRowBytes) return;
                        buf.get(rowTmp, 0, copyLen);
                        int src = 0;
                        for (int x = 0; x < frameW; x++) {
                            int red = rowTmp[src] & 0xFF;
                            int grn = rowTmp[src + 1] & 0xFF;
                            int blu = rowTmp[src + 2] & 0xFF;
                            int p565 = ((red & 0xF8) << 8) | ((grn & 0xFC) << 3) | (blu >>> 3);
                            frameScratch[dst++] = (byte) (p565 & 0xFF);
                            frameScratch[dst++] = (byte) ((p565 >>> 8) & 0xFF);
                            src += pixelStride;
                        }
                    }
                    synchronized (frameLock) {
                        if (latestRgb565 == null || latestRgb565.length != rgb565Bytes)
                            latestRgb565 = new byte[rgb565Bytes];
                        System.arraycopy(frameScratch, 0, latestRgb565, 0, rgb565Bytes);
                        frameSeq++;
                        frameTsNs = System.nanoTime();
                        hitAction = evalReflexLocked();
                    }
                    if (hitAction != null) {
                        hitAction.dispatch();
                    }
                    if (kernelOut != null) {
                        System.arraycopy(frameScratch, 0, kernelPacket, 16, rgb565Bytes);
                        kernelOut.write(kernelPacket, 0, kernelPacket.length);
                    }
                } catch (Throwable t) {
                    if (!loggedFrameError) {
                        loggedFrameError = true;
                        System.err.println("[AibUniversalAgent] Frame capture error: " + t);
                    }
                } finally {
                    img.close();
                }
            }, new Handler(ht.getLooper()));

            heldVirtualDisplay = createVirtualDisplay(dm, frameW, frameH, reader.getSurface());
        } catch (Throwable t) {
            frameCaptureError = t.toString();
            System.err.println("[AibUniversalAgent] VirtualDisplay unavailable (continuing without RGB565 stream; use adb screencap): " + t);
        }

        // Start authenticated persistent binary protocol server:
        //   - Default: localabstract Unix socket verifying peer UID in {0 (root), 2000 (shell/adbd)}
        //   - Opt-in legacy TCP (`tcp:<port>`): requires AIBRIDGE_TOKEN env var (>= 16 chars)
        if (!"0".equals(bindSpec) && !"none".equalsIgnoreCase(bindSpec)) {
            if (bindSpec.startsWith("abstract:")) {
                final String sockName = bindSpec.substring("abstract:".length());
                new Thread(() -> {
                    try (LocalServerSocket srv = new LocalServerSocket(sockName)) {
                        System.out.println("[AibUniversalAgent] Ready! screen=" + realScreenW + "x" + realScreenH
                                + " frame=" + frameW + "x" + frameH + " uid=" + Process.myUid()
                                + " capture=" + (heldVirtualDisplay != null ? "ok" : ("disabled:" + frameCaptureError))
                                + " localabstract=" + sockName);
                        while (true) {
                            LocalSocket c = srv.accept();
                            int peerUid = -1;
                            try {
                                Credentials creds = c.getPeerCredentials();
                                peerUid = (creds != null) ? creds.getUid() : -1;
                            } catch (Throwable ignored) {}
                            if (peerUid != 0 && peerUid != Process.SHELL_UID) {
                                System.err.println("[AibUniversalAgent] Rejected unauthorized peer uid=" + peerUid);
                                try { c.close(); } catch (Throwable ignored) {}
                                continue;
                            }
                            final LocalSocket client = c;
                            new Thread(() -> {
                                try {
                                    handleStreams(client.getInputStream(), client.getOutputStream(), true, client);
                                } catch (IOException ignored) {
                                    try { client.close(); } catch (Throwable ignored2) {}
                                }
                            }, "aib_conn").start();
                        }
                    } catch (Throwable t) {
                        System.err.println("[AibUniversalAgent] LocalServerSocket error: " + t);
                    }
                }, "aib_unix_srv").start();
            } else {
                String portStr = bindSpec.startsWith("tcp:") ? bindSpec.substring(4) : bindSpec;
                final int port = Integer.parseInt(portStr);
                String envTok = System.getenv("AIBRIDGE_TOKEN");
                if (envTok == null || envTok.trim().length() < 16) {
                    throw new IllegalStateException("TCP bind mode requires AIBRIDGE_TOKEN (>= 16 chars); use abstract:aibridge_agent instead.");
                }
                requiredAuthToken = envTok.trim().getBytes(StandardCharsets.UTF_8);
                if (port > 0) {
                    new Thread(() -> {
                        try (ServerSocket srv = new ServerSocket(port, 8, InetAddress.getByName("127.0.0.1"))) {
                            System.out.println("[AibUniversalAgent] Ready (token-auth TCP)! screen=" + realScreenW + "x" + realScreenH
                                    + " frame=" + frameW + "x" + frameH + " uid=" + Process.myUid()
                                    + " tcp=127.0.0.1:" + port);
                            while (true) {
                                final Socket c = srv.accept();
                                new Thread(() -> {
                                    try {
                                        c.setTcpNoDelay(true);
                                        handleStreams(c.getInputStream(), c.getOutputStream(), false, c);
                                    } catch (IOException ignored) {
                                        try { c.close(); } catch (Throwable ignored2) {}
                                    }
                                }, "aib_conn").start();
                            }
                        } catch (Throwable t) {
                            System.err.println("[AibUniversalAgent] TCP server error: " + t);
                        }
                    }, "aib_tcp_srv").start();
                }
            }
        }
        Looper.loop();
    }
}

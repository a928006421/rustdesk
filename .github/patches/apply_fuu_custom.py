#!/usr/bin/env python3
"""
Apply FUU远程 custom branding, hardcoded default self-hosted server (editable in UI,
public servers completely removed), Windows 48-FPS timer/runtime bug fixes,
default 120 FPS, and 144 FPS support to RustDesk sources.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DISPLAY_NAME = os.environ.get("FUU_APP_NAME", "FUU远程").strip() or "FUU远程"
APP_INTERNAL_NAME = "FUURemote"
ID_SERVER = os.environ.get("FUU_ID_SERVER", "1.94.58.52").strip()
RELAY_SERVER = os.environ.get("FUU_RELAY_SERVER", "1.94.58.52").strip()
PUBLIC_KEY = os.environ.get(
    "FUU_PUBLIC_KEY", "6Fc8PxkG84f0Trhxe9ei506raRVAVmLbjQSyxz51Hfs="
).strip()
DEFAULT_FPS = int(os.environ.get("FUU_DEFAULT_FPS", "120"))
MAX_FPS = int(os.environ.get("FUU_MAX_FPS", "144"))
INIT_FPS = MAX_FPS


def patch_file(rel_path: str, replacements: list[tuple[str, str]]) -> None:
    p = Path(rel_path)
    if not p.exists():
        raise FileNotFoundError(f"Missing target file: {rel_path}")
    text = p.read_text(encoding="utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    norm = text.replace("\r\n", "\n")

    for idx, (old, new) in enumerate(replacements, 1):
        old_n = old.replace("\r\n", "\n")
        new_n = new.replace("\r\n", "\n")
        if old_n not in norm:
            raise RuntimeError(
                f"Patch #{idx} target not found in {rel_path}:\n---\n{old_n[:300]}\n---"
            )
        count = norm.count(old_n)
        if count != 1:
            raise RuntimeError(
                f"Patch #{idx} matched {count} times (expected 1) in {rel_path}"
            )
        norm = norm.replace(old_n, new_n, 1)

    p.write_text(norm.replace("\n", newline), encoding="utf-8")
    print(f"[OK] Patched {rel_path} ({len(replacements)} changes)")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    print(
        f"Applying FUU custom patches: app={APP_DISPLAY_NAME} ({APP_INTERNAL_NAME}), "
        f"id={ID_SERVER}, relay={RELAY_SERVER}, default_fps={DEFAULT_FPS}, max_fps={MAX_FPS}"
    )

    # 1. libs/hbb_common/src/config.rs
    patch_file(
        "libs/hbb_common/src/config.rs",
        [
            (
                '    pub static ref APP_NAME: RwLock<String> = RwLock::new("RustDesk".to_owned());',
                f'    pub static ref APP_NAME: RwLock<String> = RwLock::new("{APP_INTERNAL_NAME}".to_owned());',
            ),
            (
                "    pub static ref DEFAULT_SETTINGS: RwLock<HashMap<String, String>> = Default::default();",
                f'''    pub static ref DEFAULT_SETTINGS: RwLock<HashMap<String, String>> = RwLock::new(HashMap::from([
        ("custom-rendezvous-server".to_owned(), "{ID_SERVER}".to_owned()),
        ("relay-server".to_owned(), "{RELAY_SERVER}".to_owned()),
        ("key".to_owned(), "{PUBLIC_KEY}".to_owned()),
        ("enable-hwcodec".to_owned(), "Y".to_owned()),
    ]));''',
            ),
            (
                'pub const RENDEZVOUS_SERVERS: &[&str] = &["rs-ny.rustdesk.com"];\n'
                'pub const RS_PUB_KEY: &str = "OeVuKk5nlHiXp+APNn0Y3pC1Iwpwn44JGqrQCsWqmBw=";',
                f'pub const RENDEZVOUS_SERVERS: &[&str] = &["{ID_SERVER}"];\n'
                f'pub const RS_PUB_KEY: &str = "{PUBLIC_KEY}";',
            ),
            (
                "        if rendezvous_server.is_empty() {\n"
                "            rendezvous_server = CONFIG2.read().unwrap().rendezvous_server.clone();\n"
                "        }",
                "        if rendezvous_server.is_empty() {\n"
                "            let cached = CONFIG2.read().unwrap().rendezvous_server.clone();\n"
                '            if !cached.contains("rustdesk.com") {\n'
                "                rendezvous_server = cached;\n"
                "            }\n"
                "        }",
            ),
            (
                "            keys::OPTION_IMAGE_QUALITY => {\n"
                '                self.get_string(key, "balanced", vec!["best", "low", "custom"])\n'
                "            }",
                "            keys::OPTION_IMAGE_QUALITY => {\n"
                '                self.get_string(key, "custom", vec!["best", "balanced", "low"])\n'
                "            }",
            ),
            (
                "            keys::OPTION_CUSTOM_IMAGE_QUALITY => self.get_num_string(key, 50.0, 10.0, 0xFFF as f64),\n"
                "            keys::OPTION_CUSTOM_FPS => self.get_num_string(key, 30.0, 5.0, 120.0),",
                "            keys::OPTION_CUSTOM_IMAGE_QUALITY => self.get_num_string(key, 100.0, 10.0, 0xFFF as f64),\n"
                f"            keys::OPTION_CUSTOM_FPS => self.get_num_string(key, {DEFAULT_FPS}.0, 5.0, {MAX_FPS}.0),",
            ),
        ],
    )

    # 2. src/common.rs: disable public-server throttling completely
    patch_file(
        "src/common.rs",
        [
            (
                "pub fn using_public_server() -> bool {\n"
                '    crate::get_custom_rendezvous_server(get_option("custom-rendezvous-server")).is_empty()\n'
                "}",
                "pub fn using_public_server() -> bool {\n"
                "    false\n"
                "}",
            ),
        ],
    )

    # 3. src/server/video_qos.rs: default 120 FPS, max 144 FPS, fast startup 60 FPS
    patch_file(
        "src/server/video_qos.rs",
        [
            (
                "pub const FPS: u32 = 30;\n"
                "pub const MIN_FPS: u32 = 1;\n"
                "pub const MAX_FPS: u32 = 120;\n"
                "pub const INIT_FPS: u32 = 15;",
                f"pub const FPS: u32 = {DEFAULT_FPS};\n"
                "pub const MIN_FPS: u32 = 1;\n"
                f"pub const MAX_FPS: u32 = {MAX_FPS};\n"
                f"pub const INIT_FPS: u32 = {INIT_FPS};",
            ),
        ],
    )

    # 4. src/server/video_service.rs:
    #    Port CrossDesk's 144 FPS Windows capture & pacing architecture:
    #    - CrossDeskFramePacer: Windows 10/11 CreateWaitableTimerExW(CREATE_WAITABLE_TIMER_HIGH_RESOLUTION)
    #      + drift-free deadline accumulator (with timeBeginPeriod(1) fallback)
    #    - Persistent tokio Runtime inside VideoFrameController (no per-frame runtime creation)
    #    - Non-blocking AcquireNextFrame(0) after first frame (like CrossDesk screen_capturer_dxgi.cpp)
    #    - Fix fatal 24ms GDI fallback suicide (try_gdi > 3 killed DXGI + NVENC VRAM in 24ms at 120/144 FPS!)
    patch_file(
        "src/server/video_service.rs",
        [
            (
                "struct VideoFrameController {\n"
                "    display_idx: usize,\n"
                "    cur: Instant,\n"
                "    send_conn_ids: HashSet<i32>,\n"
                "}\n"
                "\n"
                "impl VideoFrameController {\n"
                "    fn new(display_idx: usize) -> Self {\n"
                "        Self {\n"
                "            display_idx,\n"
                "            cur: Instant::now(),\n"
                "            send_conn_ids: HashSet::new(),\n"
                "        }\n"
                "    }",
                "#[cfg(windows)]\n"
                "struct WinTimerGuard;\n"
                "\n"
                "#[cfg(windows)]\n"
                "impl WinTimerGuard {\n"
                "    fn new() -> Self {\n"
                '        #[link(name = "winmm")]\n'
                '        extern "system" {\n'
                "            fn timeBeginPeriod(uPeriod: u32) -> u32;\n"
                "        }\n"
                "        unsafe {\n"
                "            timeBeginPeriod(1);\n"
                "        }\n"
                "        Self\n"
                "    }\n"
                "}\n"
                "\n"
                "#[cfg(windows)]\n"
                "impl Drop for WinTimerGuard {\n"
                "    fn drop(&mut self) {\n"
                '        #[link(name = "winmm")]\n'
                '        extern "system" {\n'
                "            fn timeEndPeriod(uPeriod: u32) -> u32;\n"
                "        }\n"
                "        unsafe {\n"
                "            timeEndPeriod(1);\n"
                "        }\n"
                "    }\n"
                "}\n"
                "\n"
                "#[cfg(windows)]\n"
                "struct CrossDeskFramePacer {\n"
                "    timer: *mut std::ffi::c_void,\n"
                "    deadline: Option<time::Instant>,\n"
                "    _timer_guard: WinTimerGuard,\n"
                "}\n"
                "\n"
                "#[cfg(windows)]\n"
                "impl CrossDeskFramePacer {\n"
                "    fn new() -> Self {\n"
                '        #[link(name = "kernel32")]\n'
                '        extern "system" {\n'
                "            fn CreateWaitableTimerExW(\n"
                "                lpTimerAttributes: *mut std::ffi::c_void,\n"
                "                lpTimerName: *const u16,\n"
                "                dwFlags: u32,\n"
                "                dwDesiredAccess: u32,\n"
                "            ) -> *mut std::ffi::c_void;\n"
                "            fn CreateWaitableTimerW(\n"
                "                lpTimerAttributes: *mut std::ffi::c_void,\n"
                "                bManualReset: i32,\n"
                "                lpTimerName: *const u16,\n"
                "            ) -> *mut std::ffi::c_void;\n"
                "        }\n"
                "        const CREATE_WAITABLE_TIMER_HIGH_RESOLUTION: u32 = 0x0000_0002;\n"
                "        const TIMER_ALL_ACCESS: u32 = 0x001F_0003;\n"
                "        let timer = unsafe {\n"
                "            let h = CreateWaitableTimerExW(\n"
                "                std::ptr::null_mut(),\n"
                "                std::ptr::null(),\n"
                "                CREATE_WAITABLE_TIMER_HIGH_RESOLUTION,\n"
                "                TIMER_ALL_ACCESS,\n"
                "            );\n"
                "            if !h.is_null() {\n"
                "                h\n"
                "            } else {\n"
                "                CreateWaitableTimerW(std::ptr::null_mut(), 0, std::ptr::null())\n"
                "            }\n"
                "        };\n"
                "        Self {\n"
                "            timer,\n"
                "            deadline: None,\n"
                "            _timer_guard: WinTimerGuard::new(),\n"
                "        }\n"
                "    }\n"
                "\n"
                "    fn wait(&mut self, frame_started: time::Instant, spf: Duration) {\n"
                '        #[link(name = "kernel32")]\n'
                '        extern "system" {\n'
                "            fn SetWaitableTimer(\n"
                "                hTimer: *mut std::ffi::c_void,\n"
                "                lpDueTime: *const i64,\n"
                "                lPeriod: i32,\n"
                "                pfnCompletionRoutine: *const std::ffi::c_void,\n"
                "                lpArgToCompletionRoutine: *mut std::ffi::c_void,\n"
                "                fResume: i32,\n"
                "            ) -> i32;\n"
                "            fn WaitForSingleObject(hHandle: *mut std::ffi::c_void, dwMilliseconds: u32) -> u32;\n"
                "        }\n"
                "        let now = time::Instant::now();\n"
                "        let deadline = match self.deadline {\n"
                "            Some(prev) if frame_started < prev + spf => prev + spf,\n"
                "            _ => frame_started + spf,\n"
                "        };\n"
                "        if deadline <= now {\n"
                "            self.deadline = Some(now);\n"
                "            return;\n"
                "        }\n"
                "        self.deadline = Some(deadline);\n"
                "        let remaining = deadline - now;\n"
                "        if !self.timer.is_null() {\n"
                "            let ticks_100ns = (remaining.as_nanos() / 100).max(1) as i64;\n"
                "            let due_time: i64 = -ticks_100ns;\n"
                "            let waited = unsafe {\n"
                "                SetWaitableTimer(\n"
                "                    self.timer,\n"
                "                    &due_time,\n"
                "                    0,\n"
                "                    std::ptr::null(),\n"
                "                    std::ptr::null_mut(),\n"
                "                    0,\n"
                "                ) != 0\n"
                "                    && WaitForSingleObject(self.timer, 0xFFFF_FFFF) == 0\n"
                "            };\n"
                "            if waited {\n"
                "                return;\n"
                "            }\n"
                "        }\n"
                "        if remaining > Duration::from_millis(2) {\n"
                "            std::thread::sleep(remaining - Duration::from_millis(1));\n"
                "        }\n"
                "        while time::Instant::now() < deadline {\n"
                "            std::hint::spin_loop();\n"
                "        }\n"
                "    }\n"
                "}\n"
                "\n"
                "#[cfg(windows)]\n"
                "impl Drop for CrossDeskFramePacer {\n"
                "    fn drop(&mut self) {\n"
                "        if !self.timer.is_null() {\n"
                '            #[link(name = "kernel32")]\n'
                '            extern "system" {\n'
                "                fn CloseHandle(hObject: *mut std::ffi::c_void) -> i32;\n"
                "            }\n"
                "            unsafe {\n"
                "                CloseHandle(self.timer);\n"
                "            }\n"
                "        }\n"
                "    }\n"
                "}\n"
                "\n"
                "struct VideoFrameController {\n"
                "    display_idx: usize,\n"
                "    cur: Instant,\n"
                "    send_conn_ids: HashSet<i32>,\n"
                "    rt: hbb_common::tokio::runtime::Runtime,\n"
                "}\n"
                "\n"
                "impl VideoFrameController {\n"
                "    fn new(display_idx: usize) -> Self {\n"
                "        let rt = hbb_common::tokio::runtime::Builder::new_current_thread()\n"
                "            .enable_all()\n"
                "            .build()\n"
                "            .unwrap();\n"
                "        Self {\n"
                "            display_idx,\n"
                "            cur: Instant::now(),\n"
                "            send_conn_ids: HashSet::new(),\n"
                "            rt,\n"
                "        }\n"
                "    }",
            ),
            (
                '    #[tokio::main(flavor = "current_thread")]\n'
                "    async fn try_wait_next(&mut self, fetched_conn_ids: &mut HashSet<i32>, timeout_millis: u64) {\n"
                "        if self.send_conn_ids.is_empty() {\n"
                "            return;\n"
                "        }\n"
                "\n"
                "        let timeout_dur = Duration::from_millis(timeout_millis as u64);\n"
                "        let receiver = {\n"
                "            match FRAME_FETCHED_NOTIFIERS\n"
                "                .lock()\n"
                "                .unwrap()\n"
                "                .get(&self.display_idx)\n"
                "            {\n"
                "                Some(notifier) => notifier.1.clone(),\n"
                "                None => {\n"
                "                    return;\n"
                "                }\n"
                "            }\n"
                "        };\n"
                "        let mut receiver_guard = receiver.lock().await;\n"
                "        match tokio::time::timeout(timeout_dur, receiver_guard.recv()).await {\n"
                "            Err(_) => {\n"
                "                // break if timeout\n"
                '                // log::error!("blocking wait frame receiving timeout {}", timeout_millis);\n'
                "            }\n"
                "            Ok(Some((id, instant))) => {\n"
                "                if let Some(tm) = instant {\n"
                '                    log::trace!("Channel recv latency: {}", tm.elapsed().as_secs_f32());\n'
                "                }\n"
                "                fetched_conn_ids.insert(id);\n"
                "            }\n"
                "            Ok(None) => {\n"
                "                // this branch would never be reached\n"
                "            }\n"
                "        }\n"
                "        while !receiver_guard.is_empty() {\n"
                "            if let Some((id, instant)) = receiver_guard.recv().await {\n"
                "                if let Some(tm) = instant {\n"
                '                    log::trace!("Channel recv latency: {}", tm.elapsed().as_secs_f32());\n'
                "                }\n"
                "                fetched_conn_ids.insert(id);\n"
                "            }\n"
                "        }\n"
                "    }",
                "    fn try_wait_next(&mut self, fetched_conn_ids: &mut HashSet<i32>, timeout_millis: u64) {\n"
                "        if self.send_conn_ids.is_empty() {\n"
                "            return;\n"
                "        }\n"
                "\n"
                "        let timeout_dur = Duration::from_millis(timeout_millis as u64);\n"
                "        let receiver = {\n"
                "            match FRAME_FETCHED_NOTIFIERS\n"
                "                .lock()\n"
                "                .unwrap()\n"
                "                .get(&self.display_idx)\n"
                "            {\n"
                "                Some(notifier) => notifier.1.clone(),\n"
                "                None => {\n"
                "                    return;\n"
                "                }\n"
                "            }\n"
                "        };\n"
                "        self.rt.block_on(async {\n"
                "            let mut receiver_guard = receiver.lock().await;\n"
                "            match tokio::time::timeout(timeout_dur, receiver_guard.recv()).await {\n"
                "                Err(_) => {}\n"
                "                Ok(Some((id, instant))) => {\n"
                "                    if let Some(tm) = instant {\n"
                '                        log::trace!("Channel recv latency: {}", tm.elapsed().as_secs_f32());\n'
                "                    }\n"
                "                    fetched_conn_ids.insert(id);\n"
                "                }\n"
                "                Ok(None) => {}\n"
                "            }\n"
                "            while !receiver_guard.is_empty() {\n"
                "                if let Some((id, instant)) = receiver_guard.recv().await {\n"
                "                    if let Some(tm) = instant {\n"
                '                        log::trace!("Channel recv latency: {}", tm.elapsed().as_secs_f32());\n'
                "                    }\n"
                "                    fetched_conn_ids.insert(id);\n"
                "                }\n"
                "            }\n"
                "        });\n"
                "    }",
            ),
            (
                "fn run(vs: VideoService) -> ResultType<()> {\n"
                "    let mut _raii = Raii::new(vs.idx, vs.sp.name());",
                "fn run(vs: VideoService) -> ResultType<()> {\n"
                "    #[cfg(windows)]\n"
                "    let mut frame_pacer = CrossDeskFramePacer::new();\n"
                "    let mut _raii = Raii::new(vs.idx, vs.sp.name());",
            ),
            (
                "    #[cfg(windows)]\n"
                "    let mut try_gdi = 1;",
                "    #[cfg(windows)]\n"
                "    let mut try_gdi = 1;\n"
                "    #[cfg(windows)]\n"
                "    let dxgi_first_frame_started = Instant::now();",
            ),
            (
                "        let res = match c.frame(spf) {",
                "        #[cfg(windows)]\n"
                "        let capture_timeout = if c.is_gdi() || try_gdi == 0 {\n"
                "            Duration::ZERO\n"
                "        } else {\n"
                "            Duration::from_millis(50)\n"
                "        };\n"
                "        #[cfg(not(windows))]\n"
                "        let capture_timeout = spf;\n"
                "        let res = match c.frame(capture_timeout) {",
            ),
            (
                "                    if try_gdi > 0 && !c.is_gdi() {\n"
                "                        if try_gdi > 3 {\n"
                "                            c.set_gdi();\n"
                "                            try_gdi = 0;\n"
                '                            log::info!("No image, fall back to gdi");\n'
                "                        }\n"
                "                        try_gdi += 1;\n"
                "                    }",
                "                    if try_gdi > 0 && !c.is_gdi() {\n"
                "                        if dxgi_first_frame_started.elapsed() >= Duration::from_secs(5) {\n"
                "                            c.set_gdi();\n"
                "                            try_gdi = 0;\n"
                '                            log::info!("No image for 5s, fall back to gdi");\n'
                "                        }\n"
                "                    }",
            ),
            (
                "        if elapsed < spf {\n"
                "            std::thread::sleep(spf - elapsed);\n"
                "        }",
                "        #[cfg(windows)]\n"
                "        {\n"
                "            let _ = elapsed;\n"
                "            frame_pacer.wait(now, spf);\n"
                "        }\n"
                "        #[cfg(not(windows))]\n"
                "        if elapsed < spf {\n"
                "            std::thread::sleep(spf - elapsed);\n"
                "        }",
            ),
        ],
    )

    # 5. src/client.rs: default quality 100%, always send custom_fps (default 120, up to 144) in ALL quality modes
    patch_file(
        "src/client.rs",
        [
            (
                "            let quality = if config.custom_image_quality.is_empty() {\n"
                "                50\n"
                "            } else {\n"
                "                let mut quality = config.custom_image_quality[0];\n"
                "                if !allow_more && quality > 100 {\n"
                "                    quality = 50;\n"
                "                }\n"
                "                quality\n"
                "            };\n"
                "            msg.custom_image_quality = quality << 8;\n"
                '            #[cfg(feature = "flutter")]\n'
                '            if let Some(custom_fps) = self.options.get("custom-fps") {\n'
                "                let mut custom_fps = custom_fps.parse().unwrap_or(30);\n"
                "                if !allow_more && custom_fps > 30 {\n"
                "                    custom_fps = 30;\n"
                "                }\n"
                "                msg.custom_fps = custom_fps;\n"
                "                *self.custom_fps.lock().unwrap() = Some(custom_fps as _);\n"
                "            }\n"
                "        }",
                "            let quality = if config.custom_image_quality.is_empty() {\n"
                "                100\n"
                "            } else {\n"
                "                let mut quality = config.custom_image_quality[0];\n"
                "                if !allow_more && quality > 100 {\n"
                "                    quality = 100;\n"
                "                }\n"
                "                quality\n"
                "            };\n"
                "            msg.custom_image_quality = quality << 8;\n"
                "        }\n"
                '        #[cfg(feature = "flutter")]\n'
                "        {\n"
                "            let custom_fps = self\n"
                "                .options\n"
                '                .get("custom-fps")\n'
                "                .and_then(|v| v.parse::<f64>().ok().map(|f| f.round() as i32))\n"
                f"                .unwrap_or({DEFAULT_FPS})\n"
                f"                .clamp(5, {MAX_FPS});\n"
                "            msg.custom_fps = custom_fps;\n"
                "            *self.custom_fps.lock().unwrap() = Some(custom_fps as _);\n"
                "        }",
            ),
        ],
    )

    # 5b. src/client/io_loop.rs: CRITICAL FIX! Upstream clamped custom_fps > 120 or None right back down to 30 FPS every second!
    patch_file(
        "src/client/io_loop.rs",
        [
            (
                "        let mut custom_fps = custom_fps.unwrap_or(30);\n"
                "        if custom_fps < 5 || custom_fps > 120 {\n"
                "            custom_fps = 30;\n"
                "        }",
                f"        let mut custom_fps = custom_fps.unwrap_or({DEFAULT_FPS});\n"
                f"        if custom_fps < 5 || custom_fps > {MAX_FPS} {{\n"
                f"            custom_fps = {DEFAULT_FPS};\n"
                "        }",
            ),
            (
                "        let mut limited_fps = if direct {\n"
                "            min_decode_fps * 9 / 10 // 30 got 27\n"
                "        } else {\n"
                "            min_decode_fps * 4 / 5 // 30 got 24\n"
                "        };",
                "        let mut limited_fps = if direct {\n"
                "            min_decode_fps\n"
                "        } else {\n"
                "            min_decode_fps * 9 / 10\n"
                "        };",
            ),
        ],
    )

    # 5c. src/ui_session_interface.rs: prevent non-custom quality presets from downgrading FPS to 30
    patch_file(
        "src/ui_session_interface.rs",
        [
            (
                "        if value != \"custom\" {\n"
                "            let custom_fps = *self.lc.read().unwrap().custom_fps.lock().unwrap();\n"
                "            if custom_fps.unwrap_or(30) != 30 {\n"
                "                // non custom quality use 30 fps\n"
                "                let msg = self.lc.write().unwrap().set_custom_fps(30, false);\n"
                "                self.send(Data::Message(msg));\n"
                "            }\n"
                "        }",
                "        if value != \"custom\" {\n"
                "            let custom_fps = *self.lc.read().unwrap().custom_fps.lock().unwrap();\n"
                "            if custom_fps.is_none() {\n"
                f"                let msg = self.lc.write().unwrap().set_custom_fps({DEFAULT_FPS}, false);\n"
                "                self.send(Data::Message(msg));\n"
                "            }\n"
                "        }",
            ),
        ],
    )

    # 6. src/flutter.rs & src/flutter_ffi.rs: UI window title & display name = FUU远程
    patch_file(
        "src/flutter.rs",
        [
            (
                "pub unsafe extern \"C\" fn get_rustdesk_app_name(buffer: *mut u16, length: i32) -> i32 {\n"
                "    let name = crate::platform::wide_string(&crate::get_app_name());",
                "pub unsafe extern \"C\" fn get_rustdesk_app_name(buffer: *mut u16, length: i32) -> i32 {\n"
                f'    let name = crate::platform::wide_string("{APP_DISPLAY_NAME}");',
            ),
        ],
    )
    patch_file(
        "src/flutter_ffi.rs",
        [
            (
                "pub fn main_get_app_name() -> String {\n"
                "    get_app_name()\n"
                "}\n"
                "\n"
                "pub fn main_get_app_name_sync() -> SyncReturn<String> {\n"
                "    SyncReturn(get_app_name())\n"
                "}",
                "pub fn main_get_app_name() -> String {\n"
                f'    "{APP_DISPLAY_NAME}".to_owned()\n'
                "}\n"
                "\n"
                "pub fn main_get_app_name_sync() -> SyncReturn<String> {\n"
                f'    SyncReturn("{APP_DISPLAY_NAME}".to_owned())\n'
                "}",
            ),
        ],
    )

    # 7. flutter/lib/consts.dart: default 120 FPS, max 144 FPS, default quality 100%
    patch_file(
        "flutter/lib/consts.dart",
        [
            (
                "const double kMinFps = 5;\n"
                "const double kDefaultFps = 30;\n"
                "const double kMaxFps = 120;\n"
                "\n"
                "const double kMinQuality = 10;\n"
                "const double kDefaultQuality = 50;",
                "const double kMinFps = 5;\n"
                f"const double kDefaultFps = {DEFAULT_FPS};\n"
                f"const double kMaxFps = {MAX_FPS};\n"
                "\n"
                "const double kMinQuality = 10;\n"
                "const double kDefaultQuality = 100;",
            ),
        ],
    )

    # 8. flutter/lib/common/widgets/setting_widgets.dart:
    #    1-FPS precision slider up to 144 + quick preset buttons (30/60/90/120/144 FPS)
    patch_file(
        "flutter/lib/common/widgets/setting_widgets.dart",
        [
            (
                "      if (showFps)\n"
                "        Obx(() => Row(\n"
                "              children: [\n"
                "                Expanded(\n"
                "                  flex: 3,\n"
                "                  child: Slider(\n"
                "                    value: fpsValue.value,\n"
                "                    min: kMinFps,\n"
                "                    max: kMaxFps,\n"
                "                    divisions: ((kMaxFps - kMinFps) / 5).round(),\n"
                "                    onChanged: setFps == null\n"
                "                        ? null\n"
                "                        : (double value) async {\n"
                "                            fpsValue.value = value;\n"
                "                            debouncerFps.value = value;\n"
                "                          },\n"
                "                  ),\n"
                "                ),\n"
                "                Expanded(\n"
                "                    flex: 1,\n"
                "                    child: Text(\n"
                "                      '${fpsValue.value.round()}',\n"
                "                      style: const TextStyle(fontSize: 15),\n"
                "                    )),\n"
                "                Expanded(\n"
                "                    flex: 2,\n"
                "                    child: Text(\n"
                "                      translate('FPS'),\n"
                "                      style: const TextStyle(fontSize: 15),\n"
                "                    ))\n"
                "              ],\n"
                "            )),",
                "      if (showFps)\n"
                "        Obx(() => Column(\n"
                "              crossAxisAlignment: CrossAxisAlignment.start,\n"
                "              children: [\n"
                "                Row(\n"
                "                  children: [\n"
                "                    Expanded(\n"
                "                      flex: 3,\n"
                "                      child: Slider(\n"
                "                        value: fpsValue.value.clamp(kMinFps, kMaxFps).toDouble(),\n"
                "                        min: kMinFps,\n"
                "                        max: kMaxFps,\n"
                "                        divisions: (kMaxFps - kMinFps).round(),\n"
                "                        onChanged: setFps == null\n"
                "                            ? null\n"
                "                            : (double value) async {\n"
                "                                fpsValue.value = value.roundToDouble();\n"
                "                                debouncerFps.value = value.roundToDouble();\n"
                "                              },\n"
                "                      ),\n"
                "                    ),\n"
                "                    Expanded(\n"
                "                        flex: 1,\n"
                "                        child: Text(\n"
                "                          '${fpsValue.value.round()}',\n"
                "                          style: const TextStyle(fontSize: 15),\n"
                "                        )),\n"
                "                    Expanded(\n"
                "                        flex: 2,\n"
                "                        child: Text(\n"
                "                          translate('FPS'),\n"
                "                          style: const TextStyle(fontSize: 15),\n"
                "                        ))\n"
                "                  ],\n"
                "                ),\n"
                "                Padding(\n"
                "                  padding: const EdgeInsets.only(left: 12, bottom: 6),\n"
                "                  child: Wrap(\n"
                "                    spacing: 8,\n"
                "                    runSpacing: 6,\n"
                "                    children: [30, 60, 90, 120, 144]\n"
                "                        .where((p) => p <= kMaxFps)\n"
                "                        .map((preset) => ChoiceChip(\n"
                "                              label: Text('$preset FPS'),\n"
                "                              selected: fpsValue.value.round() == preset,\n"
                "                              onSelected: setFps == null\n"
                "                                  ? null\n"
                "                                  : (_) {\n"
                "                                      final v = preset.toDouble();\n"
                "                                      fpsValue.value = v;\n"
                "                                      debouncerFps.value = v;\n"
                "                                    },\n"
                "                            ))\n"
                "                        .toList(),\n"
                "                  ),\n"
                "                ),\n"
                "              ],\n"
                "            )),",
            ),
            (
                "      setQuality: isQuanlityFixed\n"
                "          ? null\n"
                "          : (v) {\n"
                "              bind.mainSetUserDefaultOption(\n"
                "                  key: qualityKey, value: v.toString());\n"
                "            },\n"
                "      setFps: isFpsFixed\n"
                "          ? null\n"
                "          : (v) {\n"
                "              bind.mainSetUserDefaultOption(key: fpsKey, value: v.toString());\n"
                "            },",
                "      setQuality: isQuanlityFixed\n"
                "          ? null\n"
                "          : (v) {\n"
                "              bind.mainSetUserDefaultOption(\n"
                "                  key: qualityKey, value: v.round().toString());\n"
                "            },\n"
                "      setFps: isFpsFixed\n"
                "          ? null\n"
                "          : (v) {\n"
                "              bind.mainSetUserDefaultOption(\n"
                "                  key: fpsKey, value: v.round().toString());\n"
                "            },",
            ),
        ],
    )

    # 9. libs/scrap/src/common/vram.rs, hwcodec.rs, codec.rs:
    #    - vram.rs: align NVENC CBR rate-control framerate to 120 (prevents 4x bitrate burst on WAN at 120-144 FPS)
    #    - hwcodec.rs: use Quality_Low (maps to NVENC preset=p1 ultra-low-latency like CrossDesk) + DEFAULT_FPS=60
    #    - codec.rs: enable Windows zero-copy D3D11 GPU VRAM decode & render (allow-d3d-render) by default!
    patch_file(
        "libs/scrap/src/common/vram.rs",
        [
            (
                "                        kbitrate: bitrate as _,\n"
                "                        framerate: 30,\n"
                "                        gop,",
                "                        kbitrate: bitrate as _,\n"
                f"                        framerate: {DEFAULT_FPS},\n"
                "                        gop,",
            ),
        ],
    )
    patch_file(
        "libs/scrap/src/common/hwcodec.rs",
        [
            (
                "pub const DEFAULT_FPS: i32 = 30;\n"
                "const DEFAULT_GOP: i32 = i32::MAX;\n"
                "const DEFAULT_HW_QUALITY: Quality = Quality_Default;",
                "pub const DEFAULT_FPS: i32 = 60;\n"
                "const DEFAULT_GOP: i32 = i32::MAX;\n"
                "const DEFAULT_HW_QUALITY: Quality = Quality_Low;",
            ),
        ],
    )
    patch_file(
        "libs/scrap/src/common/codec.rs",
        [
            (
                "pub fn allow_d3d_render() -> bool {\n"
                "    use base::config::keys::OPTION_ALLOW_D3D_RENDER as OPTION;\n"
                "    option2bool(OPTION, &hbb_common::config::LocalConfig::get_option(OPTION))\n"
                "}",
                "pub fn allow_d3d_render() -> bool {\n"
                "    use base::config::keys::OPTION_ALLOW_D3D_RENDER as OPTION;\n"
                '    hbb_common::config::LocalConfig::get_option(OPTION) != "N"\n'
                "}",
            ),
        ],
    )

    # 9b. libs/scrap/src/dxgi/mod.rs:
    #     Port CrossDesk's zero-stall DXGI pipeline (screen_capturer_dxgi.cpp):
    #     - Copy GPU texture -> persistent copy_texture and IMMEDIATELY ReleaseFrame() so DWM 144Hz never stalls
    #     - Reuse persistent D3D11_USAGE_STAGING texture in ohgodwhat() instead of CreateTexture2D every frame
    #     - ReleaseFrame() immediately on pointer-only (LastPresentTime == 0) acquires
    patch_file(
        "libs/scrap/src/dxgi/mod.rs",
        [
            (
                "#[derive(Clone, Copy, PartialEq)]\n"
                "enum FrameState {\n"
                "    Idle,\n"
                "    Acquired,\n"
                "    Mapped,\n"
                "}\n"
                "\n"
                "pub struct Capturer {\n"
                "    device: ComPtr<ID3D11Device>,\n"
                "    display: Display,\n"
                "    context: ComPtr<ID3D11DeviceContext>,\n"
                "    duplication: ComPtr<IDXGIOutputDuplication>,\n"
                "    fastlane: bool,\n"
                "    surface: ComPtr<IDXGISurface>,\n"
                "    texture: ComPtr<ID3D11Texture2D>,\n"
                "    width: usize,\n"
                "    height: usize,\n"
                "    rotated: Vec<u8>,\n"
                "    gdi_capturer: Option<CapturerGDI>,\n"
                "    gdi_buffer: Vec<u8>,\n"
                "    saved_raw_data: Vec<u8>, // for faster compare and copy\n"
                "    output_texture: bool,\n"
                "    adapter_desc1: DXGI_ADAPTER_DESC1,\n"
                "    rotate: Rotate,\n"
                "    frame_state: FrameState,\n"
                "    hdr: Option<hdr::HdrToSdr>,\n"
                "}",
                "#[derive(Clone, Copy, PartialEq)]\n"
                "enum FrameState {\n"
                "    Idle,\n"
                "    Acquired,\n"
                "    Mapped,\n"
                "    MappedStaging,\n"
                "}\n"
                "\n"
                "pub struct Capturer {\n"
                "    device: ComPtr<ID3D11Device>,\n"
                "    display: Display,\n"
                "    context: ComPtr<ID3D11DeviceContext>,\n"
                "    duplication: ComPtr<IDXGIOutputDuplication>,\n"
                "    fastlane: bool,\n"
                "    surface: ComPtr<IDXGISurface>,\n"
                "    texture: ComPtr<ID3D11Texture2D>,\n"
                "    copy_texture: ComPtr<ID3D11Texture2D>,\n"
                "    copy_texture_desc: (u32, u32, u32),\n"
                "    staging_texture: ComPtr<ID3D11Texture2D>,\n"
                "    staging_desc: (u32, u32, u32),\n"
                "    width: usize,\n"
                "    height: usize,\n"
                "    rotated: Vec<u8>,\n"
                "    gdi_capturer: Option<CapturerGDI>,\n"
                "    gdi_buffer: Vec<u8>,\n"
                "    saved_raw_data: Vec<u8>, // for faster compare and copy\n"
                "    output_texture: bool,\n"
                "    adapter_desc1: DXGI_ADAPTER_DESC1,\n"
                "    rotate: Rotate,\n"
                "    frame_state: FrameState,\n"
                "    hdr: Option<hdr::HdrToSdr>,\n"
                "}",
            ),
            (
                "            surface: ComPtr(ptr::null_mut()),\n"
                "            texture: ComPtr(ptr::null_mut()),",
                "            surface: ComPtr(ptr::null_mut()),\n"
                "            texture: ComPtr(ptr::null_mut()),\n"
                "            copy_texture: ComPtr(ptr::null_mut()),\n"
                "            copy_texture_desc: (0, 0, 0),\n"
                "            staging_texture: ComPtr(ptr::null_mut()),\n"
                "            staging_desc: (0, 0, 0),",
            ),
            (
                "        if *info.LastPresentTime.QuadPart() == 0 {\n"
                "            return Err(std::io::ErrorKind::WouldBlock.into());\n"
                "        }\n"
                "\n"
                "        #[allow(invalid_value)]\n"
                "        let mut rect = mem::MaybeUninit::uninit().assume_init();\n"
                "        if self.fastlane {\n"
                "            wrap_hresult((*self.duplication.0).MapDesktopSurface(&mut rect))?;\n"
                "            self.frame_state = FrameState::Mapped;\n"
                "        } else {\n"
                "            self.surface = ComPtr(self.ohgodwhat(frame.0)?);\n"
                "            wrap_hresult((*self.surface.0).Map(&mut rect, DXGI_MAP_READ))?;\n"
                "            self.frame_state = FrameState::Mapped;\n"
                "        }",
                "        if *info.LastPresentTime.QuadPart() == 0 {\n"
                "            drop(frame);\n"
                "            let _ = self.release_frame();\n"
                "            return Err(std::io::ErrorKind::WouldBlock.into());\n"
                "        }\n"
                "\n"
                "        #[allow(invalid_value)]\n"
                "        let mut rect = mem::MaybeUninit::uninit().assume_init();\n"
                "        if self.fastlane {\n"
                "            wrap_hresult((*self.duplication.0).MapDesktopSurface(&mut rect))?;\n"
                "            self.frame_state = FrameState::Mapped;\n"
                "        } else {\n"
                "            let surface = self.ohgodwhat(frame.0)?;\n"
                "            drop(frame);\n"
                "            let _ = self.release_frame();\n"
                "            self.surface = ComPtr(surface);\n"
                "            wrap_hresult((*self.surface.0).Map(&mut rect, DXGI_MAP_READ))?;\n"
                "            self.frame_state = FrameState::MappedStaging;\n"
                "        }",
            ),
            (
                "        texture_desc.Usage = D3D11_USAGE_STAGING;\n"
                "        texture_desc.BindFlags = 0;\n"
                "        texture_desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;\n"
                "        texture_desc.MiscFlags = 0;\n"
                "\n"
                "        let mut readable = ptr::null_mut();\n"
                "        wrap_hresult((*self.device.0).CreateTexture2D(\n"
                "            &mut texture_desc,\n"
                "            ptr::null(),\n"
                "            &mut readable,\n"
                "        ))?;\n"
                "        (*readable).SetEvictionPriority(DXGI_RESOURCE_PRIORITY_MAXIMUM);\n"
                "        let readable = ComPtr(readable);\n"
                "\n"
                "        let mut surface = ptr::null_mut();\n"
                "        (*readable.0).QueryInterface(\n"
                "            &IID_IDXGISurface,\n"
                "            &mut surface as *mut *mut _ as *mut *mut _,\n"
                "        );\n"
                "\n"
                "        (*self.context.0).CopyResource(readable.0 as *mut _, source as *mut _);",
                "        let key = (texture_desc.Width, texture_desc.Height, texture_desc.Format);\n"
                "        if self.staging_texture.is_null() || self.staging_desc != key {\n"
                "            texture_desc.Usage = D3D11_USAGE_STAGING;\n"
                "            texture_desc.BindFlags = 0;\n"
                "            texture_desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ;\n"
                "            texture_desc.MiscFlags = 0;\n"
                "            let mut readable = ptr::null_mut();\n"
                "            wrap_hresult((*self.device.0).CreateTexture2D(\n"
                "                &mut texture_desc,\n"
                "                ptr::null(),\n"
                "                &mut readable,\n"
                "            ))?;\n"
                "            (*readable).SetEvictionPriority(DXGI_RESOURCE_PRIORITY_MAXIMUM);\n"
                "            self.staging_texture = ComPtr(readable);\n"
                "            self.staging_desc = key;\n"
                "        }\n"
                "\n"
                "        let mut surface = ptr::null_mut();\n"
                "        (*self.staging_texture.0).QueryInterface(\n"
                "            &IID_IDXGISurface,\n"
                "            &mut surface as *mut *mut _ as *mut *mut _,\n"
                "        );\n"
                "\n"
                "        (*self.context.0).CopyResource(self.staging_texture.0 as *mut _, source as *mut _);",
            ),
            (
                "            if info.AccumulatedFrames == 0 || *info.LastPresentTime.QuadPart() == 0 {\n"
                "                return Err(std::io::ErrorKind::WouldBlock.into());\n"
                "            }",
                "            if info.AccumulatedFrames == 0 || *info.LastPresentTime.QuadPart() == 0 {\n"
                "                drop(frame);\n"
                "                let _ = self.release_frame();\n"
                "                return Err(std::io::ErrorKind::WouldBlock.into());\n"
                "            }",
            ),
            (
                "            Ok((final_texture, rotation))\n"
                "        }\n"
                "    }",
                "            if final_texture == self.texture.0 as *mut c_void && !self.texture.is_null() {\n"
                "                let mut src_desc: D3D11_TEXTURE2D_DESC = mem::zeroed();\n"
                "                (*self.texture.0).GetDesc(&mut src_desc);\n"
                "                let key = (src_desc.Width, src_desc.Height, src_desc.Format);\n"
                "                if self.copy_texture.is_null() || self.copy_texture_desc != key {\n"
                "                    let mut copy_desc = src_desc;\n"
                "                    copy_desc.Usage = D3D11_USAGE_DEFAULT;\n"
                "                    copy_desc.BindFlags = D3D11_BIND_RENDER_TARGET | D3D11_BIND_SHADER_RESOURCE;\n"
                "                    copy_desc.CPUAccessFlags = 0;\n"
                "                    copy_desc.MiscFlags = 0;\n"
                "                    let mut new_tex: *mut ID3D11Texture2D = ptr::null_mut();\n"
                "                    if wrap_hresult((*self.device.0).CreateTexture2D(\n"
                "                        &copy_desc,\n"
                "                        ptr::null(),\n"
                "                        &mut new_tex,\n"
                "                    ))\n"
                "                    .is_ok()\n"
                "                        && !new_tex.is_null()\n"
                "                    {\n"
                "                        self.copy_texture = ComPtr(new_tex);\n"
                "                        self.copy_texture_desc = key;\n"
                "                    }\n"
                "                }\n"
                "                if !self.copy_texture.is_null() {\n"
                "                    (*self.context.0).CopyResource(\n"
                "                        self.copy_texture.0 as *mut _,\n"
                "                        self.texture.0 as *mut _,\n"
                "                    );\n"
                "                    final_texture = self.copy_texture.0 as *mut c_void;\n"
                "                    drop(frame);\n"
                "                    self.texture = ComPtr(ptr::null_mut());\n"
                "                    let _ = self.release_frame();\n"
                "                }\n"
                "            } else {\n"
                "                drop(frame);\n"
                "                self.texture = ComPtr(ptr::null_mut());\n"
                "                let _ = self.release_frame();\n"
                "            }\n"
                "            Ok((final_texture, rotation))\n"
                "        }\n"
                "    }",
            ),
            (
                "            if self.frame_state == FrameState::Mapped {\n"
                "                let result = if self.fastlane {\n"
                "                    wrap_hresult((*self.duplication.0).UnMapDesktopSurface())\n"
                "                } else if !self.surface.is_null() {\n"
                "                    wrap_hresult((*self.surface.0).Unmap())\n"
                "                } else {\n"
                "                    Ok(())\n"
                "                };\n"
                "                self.frame_state = FrameState::Acquired;\n"
                "                if let Err(err) = result {\n"
                "                    first_error = Some(err);\n"
                "                }\n"
                "            }",
                "            if self.frame_state == FrameState::MappedStaging {\n"
                "                if !self.surface.is_null() {\n"
                "                    if let Err(err) = wrap_hresult((*self.surface.0).Unmap()) {\n"
                "                        first_error = Some(err);\n"
                "                    }\n"
                "                }\n"
                "                self.frame_state = FrameState::Idle;\n"
                "            }\n"
                "            if self.frame_state == FrameState::Mapped {\n"
                "                let result = if self.fastlane {\n"
                "                    wrap_hresult((*self.duplication.0).UnMapDesktopSurface())\n"
                "                } else if !self.surface.is_null() {\n"
                "                    wrap_hresult((*self.surface.0).Unmap())\n"
                "                } else {\n"
                "                    Ok(())\n"
                "                };\n"
                "                self.frame_state = FrameState::Acquired;\n"
                "                if let Err(err) = result {\n"
                "                    first_error = Some(err);\n"
                "                }\n"
                "            }",
            ),
        ],
    )

    # 9c. src/server/portable_service.rs: fix 33ms (30 FPS) default timeout & 1ms Windows timer precision
    patch_file(
        "src/server/portable_service.rs",
        [
            (
                "    fn run_capture(shmem: Arc<SharedMemory>) {\n"
                "        let mut c = None;\n"
                "        let mut last_current_display = usize::MAX;\n"
                "        let mut last_timeout_ms: i32 = 33;",
                "    fn run_capture(shmem: Arc<SharedMemory>) {\n"
                '        #[link(name = "winmm")]\n'
                '        extern "system" {\n'
                "            fn timeBeginPeriod(uPeriod: u32) -> u32;\n"
                "            fn timeEndPeriod(uPeriod: u32) -> u32;\n"
                "        }\n"
                "        struct PortableTimerGuard;\n"
                "        impl Drop for PortableTimerGuard {\n"
                "            fn drop(&mut self) {\n"
                "                unsafe {\n"
                "                    timeEndPeriod(1);\n"
                "                }\n"
                "            }\n"
                "        }\n"
                "        unsafe {\n"
                "            timeBeginPeriod(1);\n"
                "        }\n"
                "        let _portable_timer_guard = PortableTimerGuard;\n"
                "        let mut c = None;\n"
                "        let mut last_current_display = usize::MAX;\n"
                "        let mut last_timeout_ms: i32 = 8;",
            ),
        ],
    )

    # 10. flutter/windows/runner/Runner.rc: clean ASCII metadata for rc.exe
    patch_file(
        "flutter/windows/runner/Runner.rc",
        [
            (
                '            VALUE "CompanyName", "Purslane Tech Pte. Ltd." "\\0"\n'
                '            VALUE "FileDescription", "RustDesk Remote Desktop" "\\0"',
                '            VALUE "CompanyName", "FUU" "\\0"\n'
                '            VALUE "FileDescription", "FUU Remote Desktop" "\\0"',
            ),
            (
                '            VALUE "ProductName", "RustDesk" "\\0"',
                '            VALUE "ProductName", "FUU Remote" "\\0"',
            ),
        ],
    )

    print("ALL FUU CUSTOM PATCHES APPLIED AND VERIFIED SUCCESSFULLY!")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[FATAL] {exc}", file=sys.stderr)
        sys.exit(1)

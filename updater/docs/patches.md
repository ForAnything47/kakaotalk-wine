# 카카오톡 전용 Wine 패치 관리

폴더 번호는 기능 구분에 사용한다. 적용 순서는 [series](../series)를 따른다. 각 줄은 patches/ 아래의 경로 하나와 그보다 먼저 적용할 패치 이름(확장자 제외)으로 구성한다. 같은 줄의 # 이후는 설명이다. 선행 조건에는 공유 구조체와 패치 문맥, 기능상 함께 사용해야 하는 순서가 포함된다. 예를 들어 tray-menu가 tray_menu 필드를 만들고 tray-activation이 tray_restore_tick을 추가한다. window-resync는 두 필드를 모두 읽는다.

## 기능별 변경과 확인 방법

경로에서 X11은 dlls/winex11.drv를 가리킨다. 옵션 이름에는 WINE_ 접두사가 붙는다. ‘실사용’ 항목은 자동 시험에서 확인할 수 없는 화면 동작이다.

| 그룹과 패치 | 이전 이름 | 대상과 해결하는 문제 | 확인 방법 |
|---|---|---|---|
| 01 [qt-popup-alpha](../patches/01-qt-transparency/qt-popup-alpha.patch) | qt-tooltip-alpha + qt-notification-alpha | X11의 bitblt.c, init.c, opengl.c, window.c, x11drv.h에서 Qt 팝업의 알파 채널을 유지한다. QT_TOOLTIP_ALPHA와 QT_NOTIFICATION_ALPHA는 각각 제어한다. | check-visual.py로 모의 창의 초기 배경과 첫 OpenGL 프레임의 투명도를 확인한다. 실제 알림도 별도로 확인한다. |
| 02 [window-restore](../patches/02-window-management/window-restore.patch) | kwin-restore | X11 window.c에서 KWin이 최소화 상태 통지를 누락한 경우 복원 요청이 막히지 않게 한다. KWIN_RESTORE | check-restore.py로 최소화 후 복원을 확인하고 실사용에서 화면 절전 복귀를 확인한다. |
| 02 [minimized-gl-size](../patches/02-window-management/minimized-gl-size.patch) | keep-minimized-gl-size | X11 init.c에서 최소화 아이콘 크기로 GL 버퍼가 축소되는 것을 막는다. KWIN_KEEP_GL_SIZE | 실사용에서 작업표시줄로 최소화와 복원을 반복해 첫 화면이 온전히 그려지는지 확인한다. |
| 02 [window-resync](../patches/02-window-management/window-resync.patch) | kwin-resync | X11 event.c, window.c, x11drv.h, include/ntuser.h, win32u/message.c에서 복원 통지와 클릭 좌표를 동기화한다. KWIN_RESYNC | check-restore.py로 무입력 복원과 이동 후 클릭 좌표를 확인한다. |
| 03 [tray-activation](../patches/03-tray-activation/tray-activation.patch) | kwin-tray-time + kwin-tray-focus | Explorer systray.c, X11 window.c, x11drv.h 및 win32u/input.c에서 트레이 입력 시각과 포커스 처리를 연결한다. KWIN_TRAY_TIME | check-restore.py로 최소화된 창과 다른 창 뒤에 가려진 창을 각각 시험한다. |
| 04 [tray-menu](../patches/04-menu-focus/tray-menu.patch) | kwin-tray-menu | X11 window.c, event.c, x11drv.h, x11drv_main.c에서 Win32 트레이 메뉴를 관리하고 외부 클릭 때 닫는다. KWIN_TRAY_MENU | check-menu.py로 WM_CANCELMODE와 외부 포커스 유지를 확인한다. |
| 04 [qt-menu-focus](../patches/04-menu-focus/qt-menu-focus.patch) | qt-menu-focus | X11 window.c와 x11drv.h에서 비활성 Qt 메뉴가 클릭 중 포커스를 가져가지 않게 한다. QT_MENU_NOFOCUS | check-focus.py로 창 종류별 WM_HINTS와 WM_PROTOCOLS를 비교한다. 실사용에서 설정 클릭, Esc, 외부 클릭을 확인한다. |
| 05 [pointer-frame](../patches/05-touchscreen/pointer-frame.patch) | pointer-frame | user32/user32.spec 및 misc.c에서 SkipPointerFrameMessages를 구현해 터치 시 예외를 방지한다. 별도 옵션이 없다. | touch.c로 양쪽 아키텍처의 프레임 순서와 잘못된 호출 처리를 확인한다. |
| 05 [touch-device](../patches/05-touchscreen/touch-device.patch) | touch-device | win32u/sysparams.c에서 직접 터치 장치 감지 결과를 Qt에 전달한다. KAKAO_DIRECT_TOUCH는 실행기가 결정한다. | direct.c와 metrics.c로 장치 필터와 설정별 반환값을 확인한다. 실사용에서 탭과 스크롤을 확인한다. |
| 06 [dwrite-cbdt](../patches/06-emoji/dwrite-cbdt.patch) | dwrite-cbdt | dwrite의 dwrite_private.h, main.c, font.c, freetype.c, opentype.c에서 CBDT 컬러 이모지의 PNG를 지원한다. DWRITE_CBDT_PNG | sweep.c로 32·64비트 글리프와 PNG 결과를 비교한다. |
| 07 [dib-png](../patches/07-clipboard/dib-png.patch) | dib-png | X11 clipboard.c에서 CF_DIB 이미지를 PNG로도 내보내고 Makefile.in에서 libpng16을 연결한다. CLIPBOARD_DIB_PNG | check-visual.py가 합성 이미지의 PNG·BMP 픽셀과 한글을 확인한다. 실제 앱 간 붙여넣기도 확인한다. |

## Wine 갱신과 관리

지원하는 Wine 버전과 소스 해시는 update.py의 VERSION과 PIN에서 관리한다. 설치한 러너 버전은 kakaotalk-wine status에서 확인한다. 새 Wine에 이미 구현된 기능은 관련 패치와 옵션, 검사를 함께 재검토한다.

개발 저장소 루트에서 다음 순서로 검사한다. 압축본에 포함된 파일 목록을 수동으로 작성하지 않는다. 설치 중 체크섬 오류가 나면 신뢰한 원본부터 확인한다.

~~~sh
git diff -- updater
# 의도한 소스 변경을 검토한 경우에만 목록을 다시 만든다.
make refresh
git diff -- updater/SHA256SUMS
make check-native check-install package
~~~

tools/kit.py가 설치 목록과 해시를 만들고 inventory.py가 필수 파일과 실제 목록을 검사한다. 배포 파일 종류를 변경할 때 두 스크립트와 설치 시험을 갱신한다. 개발용 사본의 updater에서 python3 -I patchset.py로 순서를 확인한다. 소스 경로를 전달하면 해당 디렉터리를 직접 수정하므로 새로 푼 시험용 사본에서만 실행한다. 실패한 사본을 재사용하지 않는다.

기능을 그대로 유지하는 구조 변경은 동일한 Wine 소스로 변경 전후를 비교한 뒤 격리 시험을 진행한다. [관리와 원복 방법](../README.md)을 참조한다.

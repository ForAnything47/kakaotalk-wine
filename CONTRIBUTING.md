# 개발 및 검증

처음 참여한다면 [구성 요소와 실행 흐름](docs/architecture.md)에서 수정할 파일을 찾고 [검사 순서](#검사-순서)를 따라가세요. [검증 기록](docs/verification.md)에서 자동 검사로 확인할 수 있는 범위와 실기기에서 확인할 항목을 구분했습니다.

## 이슈 등록과 풀 리퀘스트

취약점이나 개인정보 노출은 공개 이슈나 풀 리퀘스트(PR)에 적지 마세요. [보안 안내](SECURITY.md)에서 신고 방법을 먼저 확인하세요.

1. [자주 묻는 질문](docs/faq.md)과 [문제 해결](docs/troubleshooting.md)을 살펴보고 [기존 이슈](https://github.com/ForAnything47/kakaotalk-wine/issues)를 검색하세요. 같은 문제가 있다면 재현 환경이나 새로 확인한 내용을 해당 이슈에 덧붙여 주세요.
2. 새 이슈는 [버그 신고](https://github.com/ForAnything47/kakaotalk-wine/issues/new?template=bug.yml) 또는 [기능 제안](https://github.com/ForAnything47/kakaotalk-wine/issues/new?template=feature.yml) 양식을 사용하세요. 버그는 재현 순서와 기대한 결과, 실제 결과를 적어 주세요. 기능 제안은 겪고 있는 불편과 원하는 동작을 설명하면 됩니다.
3. 직접 수정한다면 별도 브랜치에서 한 가지 문제에 집중하세요. Wine 코드를 바꿀 때는 [패치 변경](#패치-변경)을 참고하세요.
4. [변경 범위에 맞는 검사](#검사-순서)를 실행하세요. 설치와 원복은 [격리 환경](#신규-설치부터-원복까지-시험)에서 확인하고, 공유할 파일과 결과에 [민감한 자료](#문제-보고와-공개-전-점검)가 없는지 확인하세요.
5. PR을 열면 [기본 양식](https://github.com/ForAnything47/kakaotalk-wine/blob/main/.github/PULL_REQUEST_TEMPLATE.md)에 맞춰 변경 목적과 영향, 검증 환경과 결과, 확인하지 못한 사항을 적어 주세요. 관련 이슈가 있으면 번호로 연결하세요.
6. GitHub Actions의 **Offline checks** 결과를 확인하세요. 검사가 실패하면 원인을 살펴보고 수정한 뒤 다시 검증하세요. 리뷰 의견을 반영하면 관리자가 변경 사항과 검사 결과를 확인하고 병합 여부를 결정합니다.

## 저장소 경계

`updater/`는 설치용 소스 전체입니다. 실행 중인 Wine 디렉터리나 사용자 홈에 설치된 업데이트 도구에서 직접 수정하면 다음 빌드에서 변경이 사라질 수 있습니다. 이 저장소에서 변경하고 검증한 뒤 배포본을 만듭니다. `tools/`와 루트 문서는 관리 도구 압축본에 들어가지 않습니다. 대응 소스에는 함께 포함합니다.

## 패치 변경

1. [패치 목록](updater/docs/patches.md)에서 해당 기능과 영향을 받는 모듈을 확인합니다. Wine에서 같은 문제를 해결했다면 패치와 관련 옵션, 검사를 함께 검토합니다.
2. `updater/patches/` 아래에 한 기능 단위로 변경합니다. 경로는 Wine 원본의 `a/`와 `b/` 기준입니다. 문맥 줄의 공백과 탭을 보존하세요.
3. [series](updater/series)에 경로와 선행 패치 이름을 기록합니다. 선행 이름에는 확장자를 붙이지 않습니다. 이름은 그룹 간에 중복되지 않아야 합니다.
4. 해당 검사와 문서를 수정합니다. 배포 파일의 종류가 바뀌면 `tools/kit.py`의 목록, `updater/inventory.py`, `updater/install.sh`, 실행 권한과 체크섬 생성을 함께 점검합니다.
5. `git status --short --untracked-files=all`로 새 파일까지 확인합니다. 특히 `updater/` 아래 문서, 테스트, 패치에 개인 자료가 섞이지 않았는지 직접 확인한 뒤 `make refresh`로 `updater/SHA256SUMS`를 갱신합니다. 기존 파일의 무결성 검사에 실패했을 때 원인을 확인하기 전에 목록부터 다시 만들지 마세요.

## 검사 순서

프로젝트 루트에서 변경 범위에 맞는 검사를 실행합니다. 설치·업데이트 도구만 바꿨다면 기존 러너로 가상 KWin에서 `make lifecycle`을 실행할 수 있습니다. 배포판별 VM 시험은 Wine이나 배포판 호환성이 달라지는 변경과 릴리스 검증에 사용합니다. 문서만 고쳐도 `updater/` 안을 바꾸었다면 위의 목록 갱신 단계가 필요합니다.

| 확인할 변경 | 명령 | 추가 준비 |
|---|---|---|
| 문서 링크, 명령 예시와 패치 목록 | `make check` | Python 3.12 이상, Bash, Git, Make, GNU coreutils |
| 설치·교체 실패 시 복원과 패키지 | `make check-install package` | 임시 홈, 개발용 도구 |
| 터치 장치 필터 | `make check-native` | C 컴파일러와 XInput 헤더 |
| 창 표시 진단 | `make check-startup` | bubblewrap, 가상 KWin과 XWayland |
| 전체 패치와 실제 앱 전환 | `make runner` 후 `make lifecycle` | 아래 빌드 입력과 로컬 설치 파일 |

`make check`는 문서의 링크, 셸 문법, 설치 폴더에 따른 `--setup` 사용, 옵션 이름과 `make lifecycle`의 필수 입력을 검사합니다. 이 단계에서는 예시를 읽기만 합니다. `make check-install`은 문서의 설치 인수를 두 설치기에 직접 전달합니다. 임시 홈에서 디스플레이를 연결하지 않고 실행해, 인수가 정상 처리되고 프리픽스 생성 전에 환경 검사에서 멈추는지 확인합니다. `make package`는 압축본을 다시 풀어 `./install.sh --setup --help`와 관리 도구만 설치하는 경로를 임시 홈에서 확인합니다. 실제 앱 설치와 원복은 아래의 격리 시험을 별도로 진행하세요.

```sh
make check-native
make package
(cd dist/development && sha256sum -c kakaotalk-wine-update.tar.gz.sha256)
git diff --check
```

실제 Wine에 맞춘 변경은 [독립 러너 빌드](#독립-러너-빌드)도 확인합니다. `make check`만으로는 Wine의 소스 문맥과 실행 시 동작을 검증할 수 없습니다. 새 Wine 버전의 태그와 SHA-256을 확인한 뒤 `updater/update.py`의 PIN을 검토합니다. 충돌이 발생하면 원본 변경을 확인하고 패치 문맥을 갱신합니다.

구조만 정리할 때는 동일한 압축본을 두 번 풀어 이전과 새 패치를 각각 적용하고 파일 내용을 비교합니다. `patchset.py`에 디렉터리를 전달하면 파일이 직접 수정되므로 일회용 소스에서 실행합니다.

### 실패 복구와 배포 검사

`make check-install`은 임시 홈에서 복사·실행기 쓰기·전환 기록 오류 후 재시도, 보관 데이터 유지, 대기 취소 및 복구를 확인합니다. `make check-release`는 작은 모의 빌드 두 개의 후보를 구분하고 덮어쓰기와 잘못된 조합을 거부하는지 확인합니다. [배포 안내](docs/releasing.md)를 참고하세요.

## 문제 보고와 공개 전 점검

- Wine 버전과 러너 리비전, 데스크톱 및 세션 종류, 재현 순서, 기대한 결과, 실제 결과, 적용한 패치 이름을 기록합니다. 가상 시험과 실사용에서 확인한 결과를 구분합니다.
- 개인 경로, 대화 내용, QR 코드, 계정 식별자와 원본 오류 덤프를 제외합니다. prefix 백업, 실행기 사본, 스크린샷, 배포 압축본과 빌드 디렉터리도 Git 추적 대상에서 제외합니다.
- 커밋할 파일과 작성자 정보를 확인합니다. 저장소 공개 전에 [출처와 라이선스 범위](NOTICE.md)를 검토합니다.

## 독립 러너 빌드

일반 사용자, x86-64 glibc Linux, Python 3.12 이상, Git, make, GCC, Clang/LLD, GNU tar와 coreutils, patch, bison, flex, pkg-config, bubblewrap, OpenSSL을 준비합니다. Wine 개발 패키지 대신 직접 빌드한 SDK를 사용합니다. 호스트에는 X11, XInput2, FreeType, fontconfig, libpng16, OpenGL 등 Wine의 개발 헤더가 필요합니다. 가상 화면 검증에는 KWin과 XWayland, dbus-run-session, xembedsniproxy, kscreen-doctor, Python의 pefile·Xlib·dbus·gi·Pillow와 Noto Color Emoji를 사용합니다. 직접 빌드 검사에는 pkg-config와 gettext의 msgfmt가 필요합니다. 8개 개발 패키지의 헤더와 링크를 확인한 다음 격리된 KWin에서 XWayland에 접속합니다. 선택적인 Wine 기능의 모든 라이브러리를 검사하지는 않습니다.

```sh
./install.sh --check-build-deps
make check-native check-install package
make runner WINE_ARCHIVE=/path/to/wine-11.23.tar.gz REVISION=local1 UNIX_OPT=1 JOBS=6
make runner WINE_ARCHIVE=/path/to/wine-11.23.tar.gz REVISION=local2 UNIX_OPT=2 JOBS=6
```

- 도구가 원본 해시를 대조하고 임시 홈에 빌드합니다. 네트워크와 개인 홈을 분리하고 시스템 Wine을 가립니다. 사용자 네임스페이스로 bubblewrap을 실행할 수 있어야 합니다.
- 기본 빌드는 범용 x86-64를 목표로 합니다. 호스트 빌드는 호스트의 glibc 버전에 영향을 받습니다. 여러 배포판용 러너를 만들 때는 아래 Ubuntu 22.04 빌드 절차를 사용하세요. 배포 대상마다 동적 라이브러리, GPU, 입력기, 트레이 및 글꼴을 별도로 검증하세요.
- dist 아래 리비전별로 러너와 대응 소스, 두 해시 파일을 생성합니다. dist/testing 아래에 일회용 설치 안내 검사기를 분리합니다. 서명은 신뢰할 수 있는 발행자가 별도로 관리한 키로 `openssl dgst -sha256 -sign "$KEY" -out "$RUNNER.sig" "$RUNNER"` 형식으로 생성합니다. 개인키를 저장소나 결과물에 넣지 마세요.
- 소스 묶음의 wine/에는 이미 패치된 전체 소스가 들어 있습니다. 빌드 옵션은 build-flags.txt 및 updater/full-build.sh에 기록합니다. 패치를 중복 적용하지 마세요. 원본으로 재빌드할 때는 등록한 해시와 일치하는 **미수정** 태그 압축본을 사용합니다.

## 신규 설치부터 원복까지 시험

소스 변경 전후로 빌드한 독립 러너 두 개가 필요합니다. 두 파일은 이 관리 도구가 지원하는 같은 Wine 버전과 패치 목록을 사용하고, winex11.so 바이너리가 달라야 합니다. 테스트에서는 Unix 모듈 최적화 옵션을 달리하여 두 빌드를 구분했습니다.

```sh
make lifecycle RUNNER_A=/path/to/first.tar.gz RUNNER_B=/path/to/second.tar.gz \
    NOTICE_EXE=/path/to/dist/testing/local1/notice.exe \
    KAKAO_INSTALLER=/path/to/KakaoTalk_Setup.exe
```

- 테스트 입력에는 직접 빌드하고 신뢰한 러너와 검사기를 사용하세요. 테스트는 임시 키를 생성해 서명 성공과 실패 경로를 검사합니다. 발행자 인증용 키는 생성하지 않습니다.
- tools/lifecycle.sh가 실제 홈, 그래픽 세션, D-Bus와 네트워크를 분리합니다. 별도 KWin에서 소프트웨어 렌더링을 사용합니다. 시스템 Wine과 pacman은 숨깁니다.
- /S 설치 중 Wine이 관리자 환경으로 인식되면 사용자 전용 안내가 나타날 수 있습니다. 격리 시험에서만 tools/setup-dialog.c가 해당 설치기 이름, 한국어 안내 문구와 확인 버튼을 검사해 진행합니다. 다른 창은 처리하지 않습니다.
- 설치, 러너 전환, 원복 세 단계에서 카카오톡 창의 클래스, 표시 상태와 크기를 확인합니다. 실행 중인 X11 드라이버의 경로와 prefix의 32·64비트 user32.dll, dwrite.dll, explorer.exe를 검사합니다. 일반 원복, 변경 후 원복 보호, 명시적 복구, 이전 데이터 보관도 검증합니다.
- 로그인과 메시지 전송은 포함하지 않습니다. 다음 Wine 버전과 다른 배포판은 별도 시험이 필요합니다. 종료 시 시험용 홈을 정리합니다.

## 관리 도구 교체 시험

깨끗한 이전 소스와 해당 소스로 빌드한 RUNNER_A, 새 소스에 맞는 RUNNER_B를 사용합니다. 예시의 모든 경로를 실제 파일에 맞게 바꾸세요. 이전 명령에서 make에 넘긴 변수는 다음 실행에 남지 않습니다. PREVIOUS_SOURCE에는 이전 저장소의 루트를 지정하세요. 이전 버전의 설치기와 updater 폴더만 읽기 전용으로 연결합니다.

```sh
make lifecycle RUNNER_A=/path/to/first.tar.gz RUNNER_B=/path/to/second.tar.gz \
    NOTICE_EXE=/path/to/dist/testing/local1/notice.exe \
    KAKAO_INSTALLER=/path/to/KakaoTalk_Setup.exe \
    PREVIOUS_SOURCE=/path/to/previous-source
```

기존 설치 → 잘못된 서명 거부 → 관리 도구 및 러너 동시 전환 → 실행 → 변경된 prefix 보호 → 명시적 원복 → 재실행 → 설치 해제를 확인합니다. 두 도구의 SHA256SUMS와 실행기 복원도 대조합니다. 관리 도구를 바꾸지 않는 시험은 PREVIOUS_SOURCE를 해제하고 같은 도구에 맞는 두 러너를 사용합니다.

make check-install은 임시 홈에서 필수 파일 누락, 중단된 최초 설치의 관리 도구 교체와 되돌리기, 실행기를 바꾼 직후 기록 저장에 실패한 경우를 검사합니다. 가상 KWin 시험에서는 3×2 DIB의 PNG와 BMP 픽셀 및 한글을 확인하고 모의 툴팁과 알림의 초기 투명도, 첫 OpenGL 프레임의 투명한 모서리와 불투명한 중심을 확인합니다.

[배포 전 점검](docs/releasing.md)과 [민감한 자료 취급](SECURITY.md)을 참고하세요.

## Ubuntu 22.04 기준으로 빌드하기

개발 PC가 사용하는 glibc가 더 최신이어도 같은 개발 환경에서 두 아키텍처를 빌드할 수 있습니다. 일반 사용자로 실행하세요. 위의 KWin 회귀 검사와 설치 안내창 검사기 컴파일은 호스트의 도구를 사용합니다. Wine과 러너에 들어가는 터치 감지 도구는 빌드 전용 루트 안에서 만듭니다.

```sh
mkdir -p work
export WINE_SYSROOT="$PWD/work/jammy"
python3 -I tools/baseline/prepare.py --download --cache work/inputs --root "$WINE_SYSROOT"
export WINE_ARCHIVE=/path/to/wine-11.23.tar.gz
make runner JOBS=6 UNIX_OPT=1 REVISION=jammy1
make runner JOBS=6 UNIX_OPT=2 REVISION=jammy2
```

- 준비 과정은 Ubuntu Base 22.04.5 amd64와 `tools/baseline/jammy.lock`의 패키지 330개를 SHA-256으로 대조합니다. curl과 GNU tar가 필요합니다. 캐시가 갖춰지면 `--download`를 생략하고 새 디렉터리에서 오프라인으로 재구성할 수 있습니다. 이전 버전의 파일이 사라진 경우에는 검증한 캐시를 사용하거나 서명된 Ubuntu 패키지 목록에서 잠금 파일을 다시 작성하세요.
- bubblewrap에서 네트워크를 분리하고 dpkg-deb로 패키지 내용만 추출합니다. 호스트 패키지 관리자와 Wine 프리픽스는 사용하지 않습니다. 임의의 루트를 신뢰하지 마세요. 잠금 파일 표시값은 입력 버전을 구분하며 생성 후 파일 변조까지 검사하지 않습니다.
- 빌드에는 이 루트를 읽기 전용으로 연결합니다. ELF에서 요구하는 glibc 버전이 2.35보다 높거나 한국어 번역이 빠졌으면 배포 묶음을 만들지 않습니다. 이 조건은 실행 시 열리는 그래픽, 오디오, 코덱 등의 라이브러리까지 보장하지 않습니다. FFmpeg, VA-API, OpenCL 등의 선택적 개발 패키지는 포함하지 않았습니다.
- `WINE_SYSROOT`는 개발자용 `make runner`, `make verify`에만 적용됩니다. 설정하지 않으면 호스트 도구로 빌드합니다. 일반 설치에는 검증한 러너 압축 파일을 전달하세요.

두 VM 도구는 새 출력 폴더에 `.gitignore`를 먼저 만듭니다. `work/` 밖을 지정해도 게스트 로그와 입력 사본이 일반 Git 추가 대상에서 빠집니다. 이미 추적 중인 파일이나 강제 추가는 막지 않습니다. 기존 출력 폴더를 재사용하지 마세요.

선택 검사로 VM 실행 명령 앞에 `KW_TEST_DAMAGED=1`을 붙이면 기본 원복 검사가 끝난 뒤 임시 설치의 실행 파일만 옮겨 보관과 재설치를 시험합니다. `PASS damaged archive and fresh reinstall`을 확인하세요. VM 내부에 설치 두 번에 필요한 추가 공간이 있어야 합니다.

## VirtualBox에서 설치와 원복 시험하기

CachyOS 호스트에서 VirtualBox 7.2와 systemd 사용자 세션, bsdtar, xorriso, Syslinux BIOS, Python Xlib 및 six, Noto Sans CJK, Noto Color Emoji, DejaVu Sans를 준비합니다. 스크립트는 호스트의 Arch 패키지 경로를 사용합니다. 필요한 경우 `SYSLINUX_BIOS`, `XORRISO`, `XORRISO_LIB`로 경로를 지정하세요. 카카오톡 설치 파일과 아래에서 시험할 환경의 공식 ISO를 별도로 준비하세요. 스크립트가 대상별로 ISO의 SHA-256을 확인한 뒤 VM을 생성합니다.

저장소 루트에서 공통 입력을 지정한 뒤 원하는 대상의 명령을 실행하세요. 각 명령의 마지막 인자는 새로 만들 시험 디렉터리입니다.

```sh
mkdir -p work
export RUNNER_A="$PWD/dist/kakaotalk-wine-11.23-jammy1/kakaotalk-wine-11.23-jammy1.tar.gz"
export RUNNER_B="$PWD/dist/kakaotalk-wine-11.23-jammy2/kakaotalk-wine-11.23-jammy2.tar.gz"
export NOTICE_EXE="$PWD/dist/testing/jammy1/notice.exe"
export KAKAO_INSTALLER=/path/to/KakaoTalk_Setup.exe

# KDE Plasma
bash tools/virtualbox/run.sh kub /path/to/kubuntu-24.04.5-desktop-amd64.iso work/kubuntu
bash tools/virtualbox/run.sh fed /path/to/Fedora-KDE-Desktop-Live-44-1.7.x86_64.iso work/fedora

# GNOME
bash tools/virtualbox/run.sh ubu /path/to/ubuntu-24.04.5.1-desktop-amd64.iso work/ubuntu-gnome
bash tools/virtualbox/run.sh fws /path/to/Fedora-Workstation-Live-44-1.7.x86_64.iso work/fedora-gnome
```

VM마다 CPU 4개와 메모리 11GiB를 지정하고 별도 VirtualBox 설정과 IPC 소켓을 사용합니다. 게스트에 네트워크, 공유 폴더, 클립보드, 드래그 앤 드롭을 연결하지 않습니다. 공식 ISO에서 꺼낸 커널과 initrd로 부팅하고 원본 ISO에서 라이브 OS를 읽습니다. 부팅용 CD의 스크립트는 게스트에서만 실행됩니다.

두 데스크톱 모두 게스트의 임시 홈과 가상 화면, XWayland 및 소프트웨어 렌더링을 사용합니다. 디스크 설치나 전체 데스크톱 로그인 세션, 실계정 로그인, 물리 터치 장치와 GPU 가속은 시험하지 않습니다.

- **KDE Plasma** (`kub`, `fed`)에서는 KWin을 실행합니다. Kubuntu 24.04.5의 KWin 5.27 가상 출력에서 XWayland가 그래픽 장치 초기화 중 종료되어 해당 시험 세션에만 `KWIN_COMPOSE=Q`와 `XWAYLAND_NO_GLAMOR=1`을 지정합니다.
- **GNOME** (`ubu`, `fws`)에서는 게스트의 시스템 D-Bus와 logind를 시작합니다. Ubuntu는 독립 세션 버스, Fedora는 시험 계정의 사용자 버스를 사용합니다. [GNOME 시험 스크립트](tools/virtualbox/gnome.sh)가 GNOME Shell과 Mutter의 D-Bus 서비스, X11 창 관리자, 공개 XWayland 디스플레이를 확인한 뒤 공통 설치 시험을 실행합니다. Ubuntu ISO 파일명은 24.04.5.1이며 게스트의 OS 표기는 24.04.5 LTS입니다.

`result.log`에서 `PASS KakaoTalk window` 세 번과 `PASS lifecycle`, `KW-PASS`를 확인하세요. GNOME에서는 `PASS GNOME Shell and Mutter`가 한 번, `PASS GNOME profile`이 세 번 기록돼야 합니다. 후자는 설치·업데이트·원복 직후 실제 앱 프로세스의 공통 옵션과 KWin 전용 옵션을 검사한 결과입니다. 실패하면 `guest.serial`에서 최초 실패 단계를 찾습니다. Ubuntu 라이브 CD를 분리하는 과정에서 종료 경고가 발생할 수 있으므로 시험 결과와 VM의 전원 종료 여부를 각각 확인하세요.

시험 디렉터리에는 로컬 설치 파일과 글꼴의 사본이 있으므로 배포에 포함하지 마세요. VM 종료 후 검사 기록을 보관하고 해당 디렉터리를 정리할 수 있습니다.

### 설치 전에 GNOME 시험이 중단된 경우

[게스트 스크립트](tools/virtualbox/guest.sh)가 시스템 버스 소켓과 `systemd-logind`를 시작합니다. 시작 명령의 제한 시간은 35초입니다. [준비 검사](tools/virtualbox/login1.py)는 그다음부터 최대 10초 동안 시스템 버스에 `org.freedesktop.login1`이 등록됐는지 확인하고(`NameHasOwner`), 등록된 서비스에 `Peer.Ping`을 보냅니다. 확인 요청으로 서비스가 자동 시작되지 않게 했습니다. 이전 `busctl status`에서 발생한 `Failed to get credentials`는 이 두 조건 중 어느 쪽이 실패했는지 알려주지 못했습니다.

`result.log`와 `diagnostics.log`에서 `KW-LOGIN1`을 찾으세요. 이 단계에서 중단되면 카카오톡 설치와 창 검사는 시작되지 않습니다.

| 기록 | 의미와 확인할 점 |
|---|---|
| `event=start` | 시작 명령의 종료 코드가 `systemctl_rc`입니다. 0이 아니면 준비 검사를 진행하지 않습니다. |
| `event=wait` | 이름 미등록, 일시적 연결 오류, 호출 시간 초과 때만 최대 0.1초 기다린 뒤 다시 시도합니다. 실제 간격에는 명령 실행 시간도 포함됩니다. 각 호출은 최대 1초이고 전체 기한을 연장하지 않습니다. |
| `event=owner` → `event=ready` | 등록 확인 뒤 응답까지 받았습니다. `attempt`는 시도 횟수, `elapsed_ms`는 준비 검사 시작 이후 경과 시간, `first`는 최초 문제 또는 `none`입니다. |
| `event=failed` | `reason=deadline`이면 기한 내 준비되지 않았습니다. `first`의 `owner-`와 `ping-`으로 처음 막힌 단계를 구분합니다. 권한 거부, 잘못된 응답이나 서비스 실패는 즉시 중단합니다. |
| `unit=…` | 시스템 버스와 logind의 상태, 부팅 후 활성화 시각(마이크로초), 재시작 횟수입니다. `units=…`만 있으면 상태 조회 자체가 실패한 것입니다. |

서비스 상태는 진단용이며 이름 등록과 응답을 대신하지 않습니다. 기한을 넘기면 마지막 상태 기록에 최대 1초를 더 쓰더라도 실패로 판정합니다. 두 로그가 비어 있다면 `guest.serial`과 호스트의 VM 실행 결과부터 확인하세요. 실패 기록과 전원 종료 여부를 보관한 뒤 새 디렉터리에서 재시험하세요. 창 관측기의 90초 제한과 성공 조건은 그대로입니다.

`make check-install`은 [준비 검사 회귀 시험](tools/check-login1.py)을 포함합니다. 이 검사만 실행하려면 저장소 루트에서 `python3 -I tools/check-login1.py`를 실행하세요. 호스트의 서비스 상태를 변경하거나 조회하지 않고 모의 응답과 시계로 지연, 서비스 소실, 권한 거부와 시간 초과를 검증합니다.

## KVM에서 설치와 원복 시험하기

[실행 도구](tools/kvm/run.sh)는 매번 새 라이브 VM을 부팅합니다. 카카오톡을 평소에 실행할 때는 KVM이 필요하지 않습니다. 아래 절차는 로컬에 준비한 입력만 사용합니다.

1. 호스트에 Bash, GNU coreutils, Python 3.12 이상, bsdtar, xorriso, QEMU x86-64(KVM, VirtIO-VGA-GL, EGL headless 지원)를 준비하세요. 일반 사용자로 `/dev/kvm`과 GPU 렌더링 장치에 접근할 수 있어야 합니다. 기본 장치는 `/dev/dri/renderD128`이며 `KVM_RENDER_NODE`로 변경할 수 있습니다. 한 번에 한 VM씩 실행하세요. 각 VM은 CPU 4개와 메모리 11 GiB를 사용하고 시작 전 가용 메모리를 확인합니다.
2. [공통 준비 코드](tools/vm-inputs.sh)의 글꼴과 Python Xlib, six 경로는 Arch 계열 기준입니다. 다른 경로라면 `VM_ASSETS` 아래에 `python/Xlib/`, `python/six.py`, `fonts/NotoSansCJK-Regular.ttc`, `fonts/NotoColorEmoji.ttf`, `fonts/DejaVuSans.ttf`를 준비하세요.
3. 기존 독립 KVM-Lab이 있다면 `export KVM_LAB="/path/to/KVM-Lab"`으로 지정할 수 있습니다. 이때 로컬 런타임 목록을 검사하고 해당 폴더의 QEMU, 펌웨어, xorriso와 입력 글꼴·Python 모듈을 사용합니다. 이 폴더는 소스나 설치 패키지에 포함되지 않습니다.
4. 아래 예시에서 두 러너, 안내 도구, 카카오톡 설치기와 ISO를 신뢰할 수 있는 실제 파일로 바꾸세요. ISO는 대상별 고정 SHA-256과 대조합니다. 게스트에 넣는 파일의 체크섬은 복사 상태를 확인합니다. 배포 서명 확인은 별도로 진행하세요.

```sh
mkdir -p work
export RUNNER_A="$PWD/dist/kakaotalk-wine-11.23-jammy1/kakaotalk-wine-11.23-jammy1.tar.gz"
export RUNNER_B="$PWD/dist/kakaotalk-wine-11.23-jammy2/kakaotalk-wine-11.23-jammy2.tar.gz"
export NOTICE_EXE="$PWD/dist/testing/jammy1/notice.exe"
export KAKAO_INSTALLER=/path/to/KakaoTalk_Setup.exe

# 원하는 배포판의 한 줄을 실행합니다.
bash tools/kvm/run.sh kub /path/to/kubuntu-24.04.5-desktop-amd64.iso work/kvm-kub
bash tools/kvm/run.sh fed /path/to/Fedora-KDE-Desktop-Live-44-1.7.x86_64.iso work/kvm-fed
bash tools/kvm/run.sh ubu /path/to/ubuntu-24.04.5.1-desktop-amd64.iso work/kvm-ubu
bash tools/kvm/run.sh fws /path/to/Fedora-Workstation-Live-44-1.7.x86_64.iso work/kvm-fws

# 반대 방향은 A와 B를 교환하고 새 폴더에 기록합니다.
RUNNER_A="$RUNNER_B" RUNNER_B="$RUNNER_A" bash tools/kvm/run.sh fed /path/to/Fedora-KDE-Desktop-Live-44-1.7.x86_64.iso work/kvm-fed-reverse
```

기본 `live` 모드는 A로 설치하고 B로 전환한 뒤 A로 원복합니다. 매번 새 시험 폴더가 필요합니다. 네트워크, 공유 폴더, 호스트 클립보드, 영구 디스크를 연결하지 않습니다. VirGL은 호스트 GPU 렌더링 장치를 사용합니다. Kubuntu에서는 게스트의 자동 로그인 대상을 Plasma로 지정합니다. GNOME에서는 Shell과 Mutter, KDE에서는 KWin의 응답을 서비스별로 최대 60초 동안 기다립니다. 라이브 세션의 실제 런타임 경로는 게스트 안에 복사한 시험 도구에만 반영합니다.

### Fedora KDE 경고 비교

같은 Fedora KDE 명령의 새 시험 폴더 뒤에 모드 하나를 추가합니다. 가상 KWin으로 실행하는 진단 시험이며 일반 로그인 결과와 따로 기록하세요.

| 모드 | 그래픽 | D-Bus |
|---|---|---|
| `baseline` | 소프트웨어 | 임시 세션 |
| `virgl` | VirGL | 임시 세션 |
| `userbus` | 소프트웨어 | systemd 사용자 버스 |

```sh
bash tools/kvm/run.sh fed /path/to/Fedora-KDE-Desktop-Live-44-1.7.x86_64.iso work/kvm-fed-baseline baseline
python3 -I tools/kvm/check.py work/kvm-fed-baseline
```

### 결과 확인과 정리

성공 시 `verdict`에 PASS가 기록됩니다. [판정 도구](tools/kvm/check.py)는 VM을 다시 부팅하지 않고 결과를 재검사합니다. `measurements.json`에서 `window_ms`는 설치·전환·원복 후 창 표시 시간입니다. `session_counts`는 KMS, dconf 순서이고 `journal_counts`는 여기에 접근성 서비스 관련 SELinux 거부 횟수가 추가됩니다. 저널을 수집하지 않은 모드는 null입니다. 경고와 기능 판정을 구분하세요.

실패하면 `qemu.log`와 `guest.log`에서 부팅, 서비스 준비, 창 표시, 모듈, 전원 종료 중 어느 단계에서 멈췄는지 확인합니다. VM이 종료된 뒤 필요한 기록을 보관하고 해당 시험 폴더를 삭제할 수 있습니다. 설치기·글꼴 사본과 호스트 경로가 들어 있으므로 시험 폴더를 공개하거나 커밋하지 마세요. VM 없이 판정 로직을 점검하려면 `python3 -I tools/check-kvm.py`를 실행하세요.

## 로그인 창이 뜨지 않을 때

`make lifecycle`과 VirtualBox·KVM 시험은 설치·업데이트·원복 직후마다 창을 관찰합니다. 설치 프로그램이 실행 중인 동안에는 이 검사가 시작되지 않습니다. 실행 후 90초 안에 `KakaoTalkUI.exe`의 X11 최상위 창이 표시 상태이고 크기가 350×450 이상이면 통과합니다. 창 내용과 실제 로그인 여부는 검사하지 않습니다. 시간 초과는 실패로 남기며 자동 재시도하지 않습니다.

VirtualBox에서는 시험 디렉터리의 `result.log`에서 최초로 실패한 단계를 찾고 `diagnostics.log`에서 같은 단계의 `KW-DIAG` 행을 읽습니다. 원본 직렬 출력은 `guest.serial`입니다. `make lifecycle`은 같은 진단 행을 터미널에 출력합니다.

| 기록 | 의미 |
| --- | --- |
| `phase`, `ms` | `install`, `update`, `rollback` 각각 실행을 시작한 뒤의 경과 시간(ms) |
| `mapped modules` | 앱 프로세스에서 Qt·Wine·그래픽 모듈이 처음 관측된 시점. 모듈이 준비를 끝냈다는 의미는 없습니다. |
| `create`, `reparent`, `map`, `unmap`, `destroy` | X11 창 이벤트. 창의 소속을 나중에 확인하면 `observed_ms`에 처음 이벤트를 읽은 시각을 남깁니다. |
| `geometry`, `visible` | 창 ID와 크기. `state=0`은 매핑 전, `1`은 상위 창 때문에 표시할 수 없는 상태, `2`는 표시 가능한 상태입니다. `visible`은 크기 조건까지 통과했음을 뜻합니다. |
| `sample`, `memory`, `threads`, `thread` | 대기가 계속되면 10·30·80초와 실패 직전에 앱 스레드 최대 128개의 상태, 누적 CPU 틱과 대기 지점, 가용 메모리를 수집합니다. 같은 TID의 틱 변화를 비교하세요. |
| `ping` | 별도 X11 연결의 왕복 응답과 KWin 또는 GNOME Shell의 D-Bus 응답을 각각 1초 한도로 확인합니다. `timeout`, `error`, `unavailable`을 구별하세요. |
| `gone-before-geometry` | X11에서 창의 크기를 조회할 때 이미 창이 사라졌습니다. 해당 창을 건너뛰고 남은 시간 안에 표시되는 창을 찾습니다. |
| `observer-exception` | 관측기에서 처리하지 못한 예외의 형식과 관측기 코드의 행 번호입니다. 예외 메시지와 창 내용은 저장하지 않습니다. |
| `timeout`, `observer-error` | 표시 기한 만료와 관측기 자체의 실패를 구분합니다. 최종 상태 수집에 약 2초가 더 걸릴 수 있습니다. |

예를 들어 894×630과 1×1 창만 `state=0`으로 남고 양쪽 응답이 정상이라면, 같은 단계에서 로그인 크기의 창을 만들었는지부터 살펴보세요. `KW-AFTER-SESSION` 아래의 프로세스 목록은 세션이 끝난 뒤의 자료입니다. 단일 대기 지점이나 그래픽 경고 횟수만으로 교착 또는 렌더링 실패를 판단할 수 없습니다.

### Wine 상세 추적

시작 타이밍에 영향을 줄 수 있어 기본값은 꺼짐입니다. 위에서 지정한 시험 입력을 그대로 사용하고, VirtualBox에서는 새 시험 디렉터리를 지정하세요.

```sh
export RUNNER_A=/path/to/first.tar.gz
export RUNNER_B=/path/to/second.tar.gz
export NOTICE_EXE=/path/to/dist/testing/local1/notice.exe
export KAKAO_INSTALLER=/path/to/KakaoTalk_Setup.exe
KW_WINE_TRACE=1 bash tools/virtualbox/run.sh fed /path/to/Fedora-KDE-Desktop-Live-44-1.7.x86_64.iso work/fedora-trace
grep 'phase=install ' work/fedora-trace/diagnostics.log
```

단일 호스트 격리 시험에서는 다음 명령을 사용하세요.

```sh
KW_WINE_TRACE=1 make lifecycle RUNNER_A=/path/to/first.tar.gz RUNNER_B=/path/to/second.tar.gz \
    NOTICE_EXE=/path/to/dist/testing/local1/notice.exe \
    KAKAO_INSTALLER=/path/to/KakaoTalk_Setup.exe
```

시험 세션 안에서만 실행기 사본의 Wine 로깅을 켭니다. `wine-wm`은 Wine이 요청한 WM_STATE 전환입니다. 동일 단계의 같은 `xid`에서 `new=1`(일반 창 표시 요청), `map`, `visible` 순서를 비교하세요. Wine의 다른 창도 요청을 보낼 수 있습니다. `gl-create`와 `gl-bind`는 EGL 또는 GLX 컨텍스트 생성·연결 함수에 처음 진입한 시점입니다. 호출 성공 여부는 별도로 확인해야 합니다.

진단 행에는 창 제목, 대화 내용, 명령행, 환경 변수, Wine 로그 원문을 저장하지 않습니다. 각 실행에서 X11 상세 기록은 128건, Wine 창 상태 요청은 64건까지 남깁니다. 앱이 뜬 뒤 관측을 시작하므로 매우 짧거나 소속 확인 전에 사라진 창은 누락될 수 있습니다. 로그 시간은 관측 시점으로, 여러 프로세스의 출력 순서가 달라질 수 있습니다. 원본 `guest.serial`에는 OS 정보가 포함되니 공유 전에 검토하세요.

### 진단 기능만 재시험하기

`make check-startup`은 bubblewrap, 가상 KWin, XWayland, Python Xlib, gdbus가 있는 호스트에서 실행합니다. 러너와 카카오톡 설치 파일은 필요 없습니다. 조회 직전 사라진 창이 성공으로 판정되지 않고 뒤에 실제로 표시된 창을 감지하는지 확인합니다. 이어서 약 2분 동안 표시가 지연된 창, 응답하지 않는 모의 X 서버, 정상 X 서버에 숨은 창 두 개만 있는 상황을 검사합니다. 두 실패 상황이 각각 90초 후 실패로 기록돼야 전체 검사가 통과합니다.

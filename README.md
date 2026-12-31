# KakaoTalk Wine

Linux에서 Windows용 카카오톡을 실행하기 위한 비공식 Wine 패치와 설치 도구입니다.

카카오톡 전용 Wine(러너)을 별도로 설치하므로 시스템 Wine이나 Bottles가 필요 없습니다. 다른 Wine 프로그램과 설정이나 사용자 데이터를 공유하지 않습니다.

**v1.0.0-rc.2** · Wine 11.23 기반의 두 번째 정식 출시 후보

[다운로드](https://github.com/ForAnything47/kakaotalk-wine/releases/tag/v1.0.0-rc.2) · [처음 설치하기](#처음-설치하기) · [업데이트 및 롤백](#업데이트-및-롤백) · [문제 해결](docs/troubleshooting.md)

## 주요 기능

- **파일 붙여넣기** — Linux 파일 관리자에서 파일을 복사하고 대화창에서 `Ctrl+V`를 누르면 파일을 첨부할 수 있습니다. 여러 파일을 함께 복사할 수 있으며 전송은 직접 확인합니다. [동작과 제한](updater/docs/patches.md#파일-붙여넣기)
- 채팅창에서 컬러 이모지와 특수문자를 표시합니다.
- 대화방에서 복사한 이미지를 Linux 앱에 붙여넣을 수 있습니다.
- 터치스크린으로 버튼을 누르거나 대화 목록을 스크롤할 수 있습니다.
- KDE Plasma에서 트레이 아이콘을 더블클릭해도 창이 앞으로 나오지 않거나, 창을 복원하면 화면이 잘리던 문제를 수정했습니다. 툴팁과 알림 주변의 검은 여백도 제거했습니다.

## 지원 환경

- **시스템** — x86-64 Linux, glibc 2.35 이상, Bash, awk, 한국어 로케일(`ko_KR.UTF-8`)
- **Python** — 설치와 관리에 사용하는 시스템 Python(`/usr/bin/python3`)의 버전이 3.11 이상이어야 합니다.
- **화면** — OpenGL과 X11 또는 XWayland(Wayland 세션)
- **글꼴** — 나눔바른고딕, Noto Sans CJK KR, 나눔고딕, Noto Sans KR 중 하나가 필요합니다. Noto Color Emoji와 DejaVu Sans도 설치하세요.
- **여유 공간** — 미리 빌드한 러너로 설치할 때 5 GiB 이상 권장. 백업 공간은 별도로 필요합니다.

GNOME에서도 이모지와 이미지 복사를 사용할 수 있습니다. KWin 전용 기능은 KDE에서만 켜집니다. [배포판별 준비 사항](updater/README.md#준비)

## 처음 설치하기

이미 `v1.0.0-rc.1`을 설치했다면 [업데이트 절차](#업데이트-및-롤백)를 따르세요.

### 1. 설치 파일 다운로드

[v1.0.0-rc.2 다운로드 페이지](https://github.com/ForAnything47/kakaotalk-wine/releases/tag/v1.0.0-rc.2)의 **Assets**에서 아래 세 파일을 내려받아 새 폴더에 저장하세요. 설치할 때는 `-source.tar.gz`로 끝나는 파일이나 GitHub의 **Source code** 압축 파일이 필요 없습니다.

| 파일 | 용도 |
|---|---|
| `kakaotalk-wine-update.tar.gz` | 설치와 업데이트에 사용하는 관리 도구 |
| `kakaotalk-wine-1.0.0-rc.2-x86_64.tar.gz` | 카카오톡 전용 Wine. 압축을 풀지 않고 사용합니다. |
| `SHA256SUMS` | 설치 파일이 배포본과 일치하는지 확인하는 체크섬 목록 |

마지막으로 [카카오 공식 배포처](https://lk.kakaocdn.net/talkpc/talk/qwin64/KakaoTalk_Setup.exe)에서 **Windows용 카카오톡 설치 파일**(`KakaoTalk_Setup.exe`)을 받으세요. 같은 폴더에 파일이 총 **4개** 있으면 준비가 끝납니다.

### 2. 관리 도구 압축 해제 및 환경 검사

파일을 모아 둔 폴더에서 터미널을 여세요. **Fish 등 다른 셸을 사용한다면 먼저 `bash`를 입력하고 Enter를 누르세요.** 아래 두 단계는 같은 Bash 터미널에서 진행합니다. `sudo`는 필요 없습니다.

신뢰할 수 있는 배포처에서 받은 파일만 사용하세요. 아래 명령은 관리 도구의 체크섬을 확인한 뒤 압축을 풉니다. 이번 후보에는 발행자 서명이 없습니다.

```sh
echo 'b3c90be1182da4e676418edf7e55d849b2a91f1ebfeaeab91fbc026cd714d2d0  kakaotalk-wine-update.tar.gz' | sha256sum -c - &&
tar -xzf kakaotalk-wine-update.tar.gz &&
cd kakaotalk-wine-update &&
/usr/bin/python3 -I deps.py --check-deps
```

`기본 의존성 검사 통과`가 표시되면 다음 단계로 넘어가세요. 오류가 나오면 [설치 문제 해결](docs/troubleshooting.md#설치가-중단될-때)을 먼저 확인하세요.

### 3. 카카오톡 설치

2단계에서 이동한 `kakaotalk-wine-update` 폴더에서 아래 명령을 실행하세요. 설치 도구가 러너의 해시를 확인한 뒤 카카오톡을 설치합니다. 현재 사용자에게만 설치한다는 안내가 뜨면 **확인**을 누르세요.

```sh
runner=kakaotalk-wine-1.0.0-rc.2-x86_64.tar.gz
hash=$(awk -v name="$runner" '$2 == name {print $1}' ../SHA256SUMS)
./install.sh --setup --runner "../$runner" --runner-sha256 "$hash" \
  --installer ../KakaoTalk_Setup.exe --silent
```

설치가 끝나면 앱 메뉴에서 **카카오톡 (Wine)** 항목을 클릭하세요. 로그인 창이 열리면 설치가 완료된 것입니다.

Wine을 [소스에서 직접 빌드](updater/README.md#프로젝트-루트에서)할 수도 있습니다. 이 경우 [빌드 도구](CONTRIBUTING.md#독립-러너-빌드)와 여유 공간 20 GiB 이상을 준비하세요.

## 사용법

터미널에서 카카오톡을 실행하려면 다음 명령을 사용하세요.

```sh
~/.local/bin/kakaotalk-wine
```

설치 상태와 사용 중인 Wine 버전은 다음 명령으로 확인할 수 있습니다.

```sh
~/.local/bin/kakaotalk-wine doctor
~/.local/bin/kakaotalk-wine status
```

## 업데이트 및 롤백

카카오톡 자체 업데이트는 앱에서 진행하세요. 전용 Wine을 업데이트할 때는 먼저 트레이에서 카카오톡을 완전히 종료하고 중요한 데이터를 별도로 백업하세요.

**v1.0.0-rc.1에서 올릴 때는 관리 도구와 러너를 함께 갱신하세요.** 파일 붙여넣기 패치가 추가되어 이전 관리 도구로는 새 러너를 불러올 수 없습니다.

1. [다운로드 단계](#1-설치-파일-다운로드)의 배포 파일 세 개를 빈 폴더에 받으세요. 업데이트에는 카카오톡 설치 파일이 필요 없습니다.
2. [관리 도구 압축 해제 및 환경 검사](#2-관리-도구-압축-해제-및-환경-검사)를 마친 뒤 같은 Bash 터미널에서 아래 명령을 실행하세요. 기존 설치에는 `--setup`을 사용하지 마세요.

```sh
runner=kakaotalk-wine-1.0.0-rc.2-x86_64.tar.gz
hash=$(awk -v name="$runner" '$2 == name {print $1}' ../SHA256SUMS)
./install.sh --upgrade-tool --runner "../$runner" --runner-sha256 "$hash"
```

기존 바로가기로 다시 실행하세요. [관리 도구 갱신과 복구](updater/README.md#관리-도구-갱신)에서 다른 설치 방식의 주의사항을 확인할 수 있습니다.

같은 패치 구성에서 러너만 교체할 때는 [러너 업데이트](updater/README.md#일반적인-사용)를 따르세요.

### 이전 버전으로 돌아가기

업데이트를 취소하려면 카카오톡을 종료하고 아래 명령을 한 번 실행하세요. 관리 도구도 함께 갱신했다면 이전 도구로 돌아갑니다. 처음 설치한 상태에서는 돌아갈 버전이 없습니다.

```sh
~/.local/bin/kakaotalk-wine rollback
```

**로그인 창만 열었다 닫아도** Wine 설정이 바뀌어 롤백이 중단될 수 있습니다. `prefix가 변경됐습니다`라는 메시지가 나오면 [백업과 복원 방법](docs/troubleshooting.md#원복이-중단될-때)을 먼저 읽어 주세요.

## 설치 해제

카카오톡을 완전히 종료한 뒤 아래 명령으로 삭제 범위를 미리 볼 수 있습니다.

```sh
~/.local/bin/kakaotalk-wine uninstall --dry-run
```

미리보기에서 보관할 항목을 확인한 뒤 `--dry-run`을 `--yes`로 바꾸면 실행기와 메뉴 바로가기가 사라집니다. 전용 Wine과 관리 도구는 그대로 남습니다.

설치 해제 시 카카오톡과 사용자 데이터가 들어 있는 폴더를 `~/.local/state/kakaotalk-runner/uninstalled-*/` 아래로 옮깁니다. 정확한 경로는 명령이 끝나면 표시됩니다. **재설치해도 이전 데이터는 자동으로 복원되지 않습니다.**

러너를 정리하거나 백업까지 지우려면 [파일 정리와 완전 삭제](updater/README.md#파일-정리와-완전-삭제)를 참고하세요. **완전 삭제는 위 보관본도 지우며 되돌릴 수 없습니다.** 필요한 자료는 먼저 관리 폴더 밖에 복사하세요.

## 검증 범위와 알려진 문제

| 시험한 버전 | 환경 | 확인한 내용 |
|---|---|---|
| v1.0.0-rc.2 | 가상 KWin·XWayland | 모의 창 파일 붙여넣기, 신규 설치, RC.1에서 갱신, 로그인 창 표시, 롤백과 재설치 |
| 이전 개발 빌드 | Kubuntu 24.04.5 LTS, Fedora KDE 44 | VirtualBox와 KVM에서 로그인 창 표시 |
| 이전 개발 빌드 | Ubuntu Desktop 24.04.5 LTS, Fedora Workstation 44 | VirtualBox와 KVM에서 로그인 창 표시 |

이전 개발 빌드의 배포판별 결과는 이번 후보의 검증 범위에 포함하지 않습니다. 실계정 로그인, 메시지 송수신, 실제 GPU와 터치스크린에서의 동작은 별도 확인이 필요합니다.

- [한글 입력이 늦거나 글씨가 너무 작을 때](docs/faq.md#글씨가-작거나-한글-입력이-늦으면-어떻게-하나요)
- [설치 파일의 해시가 다르거나 실행이 중단될 때](docs/troubleshooting.md)
- [자주 묻는 질문](docs/faq.md) · [검증 범위](docs/verification.md) · [변경 이력](CHANGELOG.md)

## 개발 및 라이선스

[프로젝트 구조](docs/architecture.md) · [Wine 패치 목록](updater/docs/patches.md) · [빌드와 테스트](CONTRIBUTING.md) · [오류 보고 시 주의사항](SECURITY.md)

Wine 수정분에는 LGPL-2.1-or-later, 독립적으로 작성한 도구와 문서에는 MIT 라이선스를 적용합니다. [라이선스](LICENSE) · [저작권과 출처](NOTICE.md)

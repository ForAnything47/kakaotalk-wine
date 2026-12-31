# 카카오톡 전용 Wine 관리 도구

Wine 11.23 원본에 7개 그룹의 패치 13개를 적용합니다. 시스템 Wine을 복사하지 않으며 패키지 관리자 훅도 등록하지 않습니다.

## 카카오톡 신규 설치

### 준비

- x86-64 Linux, glibc, Bash, GNU coreutils, Python 3.11 이상, fontconfig, desktop-file-utils, ko_KR.UTF-8 로케일, X11 또는 XWayland, OpenGL과 XInput2, libpng16이 필요합니다. 원본 다운로드에는 curl, 서명 확인에는 OpenSSL이 필요합니다.
- 저장소에서 `./install.sh --check-deps`로 기본 도구, 라이브러리 및 글꼴을 검사합니다. 배포본에서는 `python3 -I deps.py --check-deps`를 사용합니다. 러너의 ELF 버전 요구사항을 기록하고 설치 전에 glibc 버전과 필수 모듈의 ldd 결과를 확인합니다. Ubuntu 22.04 기준 빌드에서는 ELF가 요구하는 glibc 최저 버전을 2.35 이하로 제한합니다. 기존 CachyOS 빌드는 2.38 이상이 필요합니다. 배포판 버전, GPU 드라이버, glibc와 동적으로 로드되는 추가 라이브러리에 따라 호환성이 달라집니다.
- Arch 계열은 `./install.sh --install-deps`를 명시한 경우에만 pacman 설치를 제안합니다. Debian·Ubuntu, Fedora, openSUSE 계열은 패키지 예시를 출력합니다. Kubuntu와 Fedora KDE 라이브 VM은 미리 준비한 글꼴과 한국어 로케일을 사용합니다. 패키지 자동 설치 기능은 검증 범위에서 제외합니다.
- 한글 글꼴은 나눔바른고딕, Noto Sans CJK KR, 나눔고딕, Noto Sans KR 순으로 선택합니다. 이모지와 기호에는 Noto Color Emoji와 DejaVu Sans가 필요합니다.
- 로컬 파일과 SHA-256만 사용하는 X11 환경에서는 curl, OpenSSL 명령과 XWayland를 요구하지 않습니다. 설치 전 검사에 `--download`를 붙이면 curl, `--signature`를 붙이면 OpenSSL을 확인합니다. 두 옵션을 함께 쓸 수 있습니다. Wayland 세션과 직접 빌드에는 XWayland가 필요합니다. 실제 설치에서는 입력 파일과 검증 방식을 보고 필요한 도구를 선택합니다.

- KDE에서 XWayland로 실행하면 KWin 전용 보정이 켜집니다. GNOME과 기타 환경에서는 이모지와 이미지 복사 옵션을 켜고 KWin 보정은 끕니다. `KAKAO_WINE_PROFILE=generic kakaotalk-wine`로 수동 선택할 수 있습니다. 지원 값은 auto, kde, gnome, generic입니다. 터치 장치는 별도로 감지합니다. Wayland 네이티브 Wine 드라이버는 검증 대상에서 제외했습니다.

### 직접 빌드 전 확인

`--check-build-deps`는 pkg-config와 GCC로 X11, Xi, Xext, Xrender, FreeType, fontconfig, PNG, OpenGL의 헤더와 링크를 검사합니다. 이어서 네트워크가 없는 임시 홈에 가상 KWin을 띄우고 XWayland 연결을 확인합니다. 사용자 네임스페이스나 가상 출력이 차단된 환경에서는 사전 빌드 러너를 사용하는 방법도 있습니다. 빌드 검사에는 gettext의 msgfmt도 필요합니다.

작업 전 권장 여유 공간은 직접 빌드 20 GiB, 사전 빌드 러너 설치 5 GiB입니다. 예상치를 안내하며 이 수치로 실행을 차단하지 않습니다. 실제 사용량은 빌드 옵션과 파일 시스템에 따라 다릅니다. 백업과 업데이트에는 기존 prefix 크기와 보관할 러너만큼의 여유를 추가하세요. 임시 경로가 다른 디스크라면 별도로 확인하세요.

### 실행

**현재 폴더부터 확인하세요.** 이 문서 옆에 `deps.py`와 `series`가 있으면 관리 도구 폴더입니다. 상위에 `Makefile`과 `updater/`가 함께 있으면 그 상위 폴더가 프로젝트 루트입니다. 일반 사용자로 아래 예시 중 하나만 선택하세요. `/path/to/…`와 `<확인한 SHA-256>`은 실제 경로와 별도로 신뢰한 실행용 러너의 해시로 바꾸세요. `-source.tar.gz`는 대응 소스입니다.

#### 관리 도구 압축을 푼 폴더에서

`./install.sh`만 실행하면 관리 도구만 설치됩니다. 카카오톡도 설치하려면 **`--setup`** 을 맨 앞에 넣습니다.

미리 빌드된 러너를 사용할 때

```sh
python3 -I deps.py --check-deps
./install.sh --setup --runner /path/to/runner.tar.gz --runner-sha256 '<확인한 SHA-256>' \
    --installer /path/to/KakaoTalk_Setup.exe --dpi 144
```

Wine 원본에서 빌드할 때

```sh
python3 -I deps.py --check-build-deps
./install.sh --setup --build-from-source --archive /path/to/wine-11.23.tar.gz \
    --installer /path/to/KakaoTalk_Setup.exe --dpi 144 -j 4
```

#### 프로젝트 루트에서

루트의 설치기가 `--setup`을 붙여 줍니다. 미리 빌드된 러너를 사용할 때

```sh
./install.sh --check-deps
./install.sh --runner /path/to/runner.tar.gz --runner-sha256 '<확인한 SHA-256>' \
    --installer /path/to/KakaoTalk_Setup.exe --dpi 144
```

Wine 원본에서 빌드할 때

```sh
./install.sh --check-build-deps
./install.sh --build-from-source --archive /path/to/wine-11.23.tar.gz \
    --installer /path/to/KakaoTalk_Setup.exe --dpi 144 -j 4
```

#### 설치 마무리

러너를 지정하지 않으면 전체 빌드를 수행합니다. 원본과 설치 파일은 생략할 경우 공식 배포처에서 받습니다. Wine 원본은 등록된 버전과 해시만 허용합니다. 카카오 설치 파일이 갱신되면 직접 확인한 로컬 파일에 한해 `--installer-sha256`을 사용할 수 있습니다. 해시 검사는 Windows 전자서명 검사와 별개입니다.

1. 러너의 무결성을 확인하거나 전체 빌드와 가상 KWin 테스트를 진행합니다.
2. 빈 전용 prefix에 글꼴 대체, 기호, 배율, 더블클릭 범위 10×10을 설정합니다. 배율은 Xft.dpi를 읽고 값이 없으면 96을 사용합니다. `--dpi 144`는 150%입니다. 지정 범위는 96~288입니다.
3. 카카오톡 공식 설치 마법사에서 현재 사용자용 기본 경로로 설치합니다. 완료 화면에서 자동 실행은 끄고 마법사를 닫습니다. Wine에서 관리자 실행 안내가 표시될 수 있습니다. `--silent`는 설치기의 /S 옵션을 요청하며 버전에 따라 현재 사용자 전용 안내를 직접 확인해야 합니다.
4. 실행 파일이 확인되면 전용 실행기와 앱 메뉴의 **카카오톡 (Wine)** 항목을 등록합니다. 그때부터 실행하고 로그인하면 됩니다. 시스템 Wine으로 같은 prefix를 열지 마세요.

설치가 중단되고 관리 도구만 남았다면 같은 버전으로 다시 시도할 수 있습니다. 이미 존재하는 실행기, prefix, 바로가기 또는 다른 버전의 도구는 덮어쓰지 않습니다. 한글 마지막 음절이 늦게 보이면 Fcitx5의 XIM UseOnTheSpot 설정을 살펴보세요. 이 옵션은 다른 XIM 앱에도 영향을 주므로 자동으로 바꾸지 않습니다.

### 설치 후 관리

`~/.local/bin`이 PATH에 없다면 명령 앞에 해당 경로를 붙입니다. 실행기와 관리 도구가 설치된 뒤에는 저장소가 없어도 동작합니다.

| 신규 설치 명령 | 동작 |
| --- | --- |
| `kakaotalk-wine` | 전용 러너로 카카오톡 실행 |
| `kakaotalk-wine doctor` | 환경, 글꼴, 설치 파일, 터치 장치 및 러너 확인 |
| `kakaotalk-wine status` | 전용 러너 무결성, 버전, 대기 및 전환 기록 확인 |
| `kakaotalk-wine update` | 카카오톡을 완전히 종료한 뒤 러너를 빌드하고 전환 |
| `kakaotalk-wine build`, `kakaotalk-wine activate` | 빌드와 전환을 따로 실행 |
| `kakaotalk-wine cancel` | 대기 중인 전환만 취소하고 러너와 이력을 보존 |
| `kakaotalk-wine recover` | 중단된 전환을 먼저 수습. 전환 기록이 없으면 무효인 대기만 해제 |
| `kakaotalk-wine rollback` | 업데이트 전 러너로 복구. 레지스트리 등 변경 시 중단 |
| `kakaotalk-wine rollback --restore-prefix` | 현재 데이터를 별도 보관하고 전환 전 prefix도 복구 |
| `kakaotalk-wine repair` | 누락된 실행기·바로가기를 다시 생성. 실행기가 없으면 `kakaotalk-wine-update repair` 사용 |
| `kakaotalk-wine clean` | 신규 설치 중 실패해 남은 임시 러너 정리 |
| `kakaotalk-wine uninstall --yes` | 실행기와 메뉴 항목 해제. prefix와 설치 기록은 `~/.local/state/kakaotalk-runner/uninstalled-*`에 보관 |

새 러너를 처음 실행하면 Wine이 prefix에 32비트와 64비트 모듈을 다시 복사합니다. 같은 버전에서 패치만 바뀌어도 이 과정이 필요합니다. 설치 안내에서 대기하는 문제를 막기 위해 전용 실행기에서 Wine Mono와 Gecko 로딩을 끕니다. 다른 Wine 앱의 설정은 유지됩니다.

업데이트는 Wine 러너를 바꾸며 카카오톡 자체 업데이트는 앱에서 관리합니다. 원복 전후의 대화 데이터는 자동 병합되지 않습니다. 기본 설치 해제 후에도 관리 도구와 러너, 백업은 유지합니다. 보관한 prefix에는 개인 정보가 포함될 수 있습니다. 이 디렉터리를 공유하지 마세요.

### 파일 정리와 완전 삭제

카카오톡과 전용 Wine을 종료하고 한 가지 범위만 선택하세요. 설치 해제 후에는 `~/.local/bin/kakaotalk-wine-update`로 계속 관리할 수 있습니다.

| 미리보기 명령 | 실행 시 처리 |
|---|---|
| `kakaotalk-wine clean --dry-run` | 신규 설치 실패로 남은 임시 러너만 정리 |
| `kakaotalk-wine clean --old --dry-run` | 임시 러너와 사용하지 않는 러너 정리. 현재·대기·연속 원복에 필요한 러너와 데이터 백업 유지 |
| `kakaotalk-wine uninstall --dry-run` | 실행기, 메뉴, 설치 기록과 전용 폴더를 `uninstalled-*`로 이동 |
| `kakaotalk-wine uninstall --remove-runners --dry-run` | 설치 해제 후 기록으로 확인된 전용 러너까지 제거. 데이터, 백업과 관리 도구 유지 |
| `kakaotalk-wine uninstall --purge --dry-run` | 설치된 전용 Wine, 현재와 과거의 카카오톡 데이터, 원복 백업, 작업 이력과 관리 도구 영구 삭제 |

`clean`은 `--dry-run`을 빼면 실행합니다. `uninstall`은 `--dry-run` 대신 `--yes`를 지정해야 합니다. 두 옵션을 함께 사용하면 중단합니다. 표시 용량은 대상 파일의 논리 크기 합계이며 보관만 하는 데이터는 제외합니다. `--remove-runners` 실행 후에는 기존 원복 명령으로 바로 복구할 수 없습니다.

**완전 삭제는 되돌릴 수 없습니다.** `~/.local/state/kakaotalk-runner/` 안의 과거 설치 보관본, 전환별 `prefix.before`와 `~/.local/share/wineprefixes/kakaotalk-before-rollback-*` 등 확인된 백업도 지웁니다. 필요한 자료는 먼저 관리 경로 밖에 복사하세요. 시스템 Wine, 다른 프리픽스, 시스템 글꼴과 입력기 설정, 별도 다운로드와 빌드 결과물은 유지합니다.

관리 도구는 원복 직전 백업의 폴더 이름, 파일시스템과 폴더 식별 번호, 폴더 상태 변경 시각을 작업 기록(`rollback-prefix.json`)과 대조합니다. 수동 사본, 같은 위치에 새로 만든 폴더, 생성 기록이 없는 백업은 삭제 대상에서 제외합니다. 완전 삭제 후에도 `~/.local/share/wineprefixes/`에 이런 백업이 남을 수 있습니다.

기록과 일치하지 않는 경로, 수정한 실행기, 미등록 파일, 별도로 마운트한 폴더 등이 발견되면 해당 정리를 중단할 수 있습니다. 이름만 비슷한 외부 러너는 선택하지 않습니다. 미완료 전환은 먼저 `status`와 `recover`로 확인하세요. 삭제 중 발생한 입출력 오류는 자동으로 되돌릴 수 없으므로 남은 파일을 확인하고 다시 미리보기 하세요.

### 실행 파일이 사라졌을 때

카카오톡을 완전히 닫고 설치 폴더와 백업을 보존하세요. `repair`는 실행기와 메뉴 항목만 다시 만듭니다. `KakaoTalkUI.exe`가 사라져 일반 설치 해제가 실패할 때만 `kakaotalk-wine uninstall --archive-damaged --yes`로 기존 데이터를 보관한 뒤 새로 설치할 수 있습니다. 이전 대화가 새 설치로 자동 이전되지는 않습니다.

이 도구로 새로 설치하면서 만든 `.kakaotalk-install`과 최초 설치 기록이 일치해야 합니다. 전환 대기가 남았다면 먼저 `status`를 확인하고 `cancel`로 대기만 해제하세요. 사용자 수정 파일, 다른 설치 표식이 있거나 예전 설치여서 표식이 없으면 중단합니다. 표식을 직접 만들거나 기존 폴더를 지우지 마세요.

### 대기와 복구

종료 후 `kakaotalk-wine status`를 먼저 확인합니다. 유효한 대기는 `activate`로 적용하거나 `cancel`로 취소합니다. 실행기 기준이 달라졌거나 중단된 대기가 남았다면 `recover`로 현재 설치와 이력을 대조합니다. 손상되거나 불명확한 상태에서는 자동 변경을 멈춥니다. 미완료 전환 기록이 있으면 `recover`는 교체 전 실행기가 남은 경우 도구와 프리픽스 교환을 취소하고, 새 실행기가 확인되면 전환 기록을 마무리합니다. 양쪽 데이터와 백업을 보존합니다. 복구 후 `status`를 다시 확인하세요.

도구 동시 교체 중 구버전으로 돌아가 새 명령을 인식하지 못하면 전환에 사용한 새 프로젝트 루트에서 `python3 -I updater/update.py recover`를 실행하세요. 전원 차단이나 파일 손상까지 복구를 보장하지 않습니다.

원복 시 복사를 마친 후에만 별도의 보관 경로를 사용합니다. 직전 데이터는 성공 시 출력되는 경로에 남습니다. 오류나 중단이 발생하면 앱을 닫은 채 `status`를 확인하세요. 미완료 전환이 있으면 `recover` 실행 후 `status`를 다시 확인하세요. 실행기 교체 전이면 기존 상태를 복구하고 교체 후이면 남은 기록을 완성하므로 원복 명령을 바로 반복하지 마세요. 강제 종료나 전원 손실로 상태가 불명확하면 관련 폴더를 지우지 말고 먼저 보존하세요. 원복에 성공하면 기존 실행기를 대상으로 준비했던 전환 대기도 해제됩니다.

## 패치 구성

[기능별 변경점과 검증 방법](docs/patches.md) · [적용 순서 및 선행 조건](series)

기존 13개 패치에서 툴팁과 알림의 투명도 처리, 트레이 입력 시각과 포커스 처리를 각각 하나로 합쳤다. 기존 러너에 보관된 source/patch-kit은 해당 빌드의 기록이므로 갱신하지 않는다. 현재 도구의 status에는 다음 빌드에 사용할 패치 수가 표시된다. 전환 대기 중인 ready 기록이 있으면 관리 도구 갱신을 중단한다. 기존 도구에서 먼저 확인한다.

## 일반적인 사용

카카오톡을 트레이에서 완전히 종료하고 아래 명령 중 한 가지를 선택합니다. 아래 예시의 경로와 해시를 실제 값으로 바꾸세요. 먼저 시험용 러너를 준비하려면 `update` 대신 `build`를 쓰고, 확인 후 `kakaotalk-wine activate`로 전환합니다. 전환 중에는 실행하지 마세요.

해시를 별도로 확인한 경우

```sh
kakaotalk-wine update --runner /path/to/next.tar.gz --runner-sha256 '<확인한 SHA-256>'
```

신뢰한 공개키와 분리 서명이 있는 경우

```sh
kakaotalk-wine update --runner /path/to/next.tar.gz --signature /path/to/next.sig --public-key /path/to/trusted.pem
```

직접 빌드하는 경우

```sh
kakaotalk-wine update --build-from-source --archive /path/to/wine-11.23.tar.gz
```

러너 입력에는 신뢰한 SHA-256 또는 별도의 PEM 공개키와 OpenSSL SHA-256 분리 서명이 필요합니다. 둘 다 지정하면 모두 검사합니다. 같은 출처에서 받은 해시 파일은 손상 검사에 쓸 수 있습니다. 발행자 확인에는 독립적으로 신뢰한 키 또는 해시가 필요합니다. 이 도구는 공개 릴리스를 자동 검색하지 않습니다. 러너와 도구의 Wine 버전과 패치 묶음이 다르면 설치를 중단합니다.

## 관리 도구 갱신

업데이트 명령은 설치된 도구가 지원하는 같은 패치 묶음의 러너를 전환합니다. 패치 구성이나 관리 도구가 달라진 경우에는 카카오톡을 완전히 종료하고 **신뢰한 새 소스의 루트**에서 다음 두 명령 중 하나를 사용합니다. 저장소나 키를 자동 검색하지 않습니다.

~~~sh
./install.sh --upgrade-tool --runner /path/to/next.tar.gz --runner-sha256 '<확인한 SHA-256>'
~~~

또는 Wine 원본에서 직접 빌드합니다.

~~~sh
./install.sh --upgrade-tool --archive /path/to/wine-11.23.tar.gz -j 4
~~~

러너 서명은 --runner-sha256 대신 --signature와 --public-key를 함께 전달할 수 있습니다. 관리 도구 압축본에서는 압축을 푼 폴더의 install.sh에 같은 인수를 전달합니다. 이번 기능이 이미 설치된 실행기는 다음과 같이 새 소스 폴더를 지정할 수도 있습니다.

~~~sh
kakaotalk-wine upgrade-tool /path/to/new-source --runner /path/to/next.tar.gz --runner-sha256 '<확인한 SHA-256>'
~~~

1. 전용 독립 설치 기록과 실행기, 관리 도구, 사용 중인 러너의 연결을 확인합니다. 수정된 실행기, 다른 도구에 속한 설치, 대기 중인 러너가 있으면 중단합니다. 예전 pacman 기반 설치는 변환하지 않습니다.
2. 새 도구로 러너를 검사하고 새 실행기를 준비합니다. prefix를 백업하고 기존 도구는 ~/.local/share/.kakaotalk-tool-작업번호에 보관합니다. 설치된 명령의 경로는 유지됩니다. 도구 디렉터리 교환에는 renameat2가 필요합니다.
3. 전환 중 기록 저장에 실패하면 원인을 해결한 뒤 위의 ‘대기와 복구’ 절차를 따르세요. 강제 종료나 전원 손실은 자동 복구를 보장하지 않습니다. 작업 도중에는 앱을 실행하지 마세요.
4. 전환 후 kakaotalk-wine status와 doctor로 확인하세요. 직전 전환으로 돌아가려면 kakaotalk-wine rollback을 사용합니다. 변경된 prefix도 복구하려면 아래 데이터 보관 설명을 확인한 뒤 rollback --restore-prefix를 선택합니다. 도구도 함께 교체한 전환이라면 이전 도구로 돌아갑니다.

**최초 설치 도중 중단된 경우** prefix가 이미 있으면 삭제하거나 설치를 반복하지 마세요. 설치 기록과 실행기, prefix를 함께 보존하고 먼저 최초 설치가 어디까지 진행됐는지 확인하세요. `recover`는 최초 설치를 마무리하지 않습니다. 이전 도구만 남고 앱, prefix, 전환 기록이 없을 때는 새 소스에서 ./install.sh --upgrade-tool --tool-only로 교체할 수 있습니다. 다시 설치하기 전에는 ./install.sh --upgrade-tool --tool-only --undo-tool로 직전 도구를 복원할 수 있습니다.

## 처리 방식 및 검사 범위

1. 개발 빌드는 네트워크와 실사용 홈을 분리하고 Wine 설치 경로를 가립니다. 패치 적용과 WoW64 전체 빌드 후 새 SDK로 시험 프로그램을 만듭니다.
2. 전용 러너에는 로더, 서버, 32·64비트 Windows 모듈, Unix 모듈, 공용 데이터와 장치 감지기를 포함합니다. 배포용 파일을 가져올 때는 아카이브 검증 후 일반 파일만 추출하고 실행 별칭을 생성합니다.
3. 소스 빌드 시 빈 prefix와 가상 KWin에서 32·64비트 이모지, 터치, 트레이, 포커스, 창 복원을 검사합니다. 미리 빌드된 러너 설치 시에는 컴파일러와 가상 KWin이 필요하지 않습니다.
4. 전환 전에 전용 프로세스 종료를 확인하고 prefix를 백업합니다. 전환 후 Wine이 처음 시작할 때 패치 모듈을 다시 복사하도록 wine.inf의 수정 시각을 구분합니다. 명시적인 prefix 원복은 Linux renameat2의 디렉터리 교환을 사용합니다. 지원되지 않으면 중단합니다.

## 트레이 더블클릭 복원 패치

`tray-activation.patch`는 XEmbed 프록시를 통해 전달된 트레이 입력의 시각이 메인 창에 반영되지 않아 KWin이 활성화를 거부하는 경우를 처리한다. 첫 전환 시 실행기에 `export WINE_KWIN_TRAY_TIME=1`을 한 번 추가한다. 이전 실행기는 백업에 그대로 둔다.

- Explorer의 systray.c가 왼쪽 더블클릭을 판정한 직후 아이콘 소유 창과 GetTickCount 값을 트레이 창 속성에 기록한다. 다음 왼쪽 또는 오른쪽 누름은 이전 기록을 무효화한다.
- winex11.drv는 KakaoTalkUI.exe에서 동일한 GUI 스레드가 소유한 일반 최상위 창이 최소화에서 복원될 때만 최근 기록을 한 번 꺼낸다. 팝업 도구창과 비활성 창은 제외한다.
- Wine이 창을 다시 표시하기 직전 WM_STATE 통지의 X 서버 시각에서 경과 시간을 빼서 클릭 시각을 추정하고 _NET_WM_USER_TIME을 갱신한다. 500ms 이상 지났거나 알맞은 통지가 없으면 건너뛴다. KWin 규칙, 마우스 설정과 전역 포커스 정책은 바꾸지 않는다.
- 가상 KWin에서 사용하는 KakaoTalkUI.exe는 tests/restore.c에서 컴파일한 시험 파일이다. 실제 카카오톡에 설치하지 않는다.

## 최소화하지 않은 창의 트레이 포커스 처리

같은 `tray-activation.patch`의 win32u 처리도 `WINE_KWIN_TRAY_TIME=1`과 트레이 입력 기록을 공유한다. 창이 다른 앱 뒤에 있을 때는 기존 X11 재표시 경로를 거치지 않는다. Explorer가 클릭을 받고 카카오톡에는 알림 메시지만 전달하기 때문에 Wine 서버가 카카오톡의 포커스 요청을 거부할 수 있다.

- dlls/win32u/input.c의 NtUserSetForegroundWindow에서 원래 요청이 ERROR_ACCESS_DENIED로 실패한 경우만 검사한다.
- KakaoTalkUI.exe가 직접 활성화를 요청한 일반 최상위 창이 표시 중이고 최소화되지 않았으며 현재 전경이 Wine 트레이 아이콘인 경우로 제한한다. 요청한 스레드는 아이콘 소유 창과 대상 창을 모두 소유해야 한다. 도구창, 다른 창에 종속된 창, 비활성화 창은 제외한다.
- 500ms 미만인 왼쪽 더블클릭 기록을 한 번 소비한다. Wine의 set_user_input_time으로 이 스레드에 입력 시각을 반영하고 기존 전경 요청을 한 번만 재시도한다. KWin 규칙을 완화하거나 창 제목으로 대상을 추측하지 않는다.
- 빌드 시 x86_64-unix/win32u.so를 같은 소스로 다시 만든다. 트레이 활성화 경로는 한 설정을 공유하고 USER32 터치 패치는 추가 설정이 없다. 고정 옵션 10개에 터치 장치 감지 결과가 추가된다.

## 복원 후 창을 옮기면 클릭이 빗나가는 문제

`window-resync.patch`는 winex11.drv의 event.c, window.c, x11drv.h와 include/ntuser.h, win32u/message.c를 수정한다. winex11.so와 win32u.so는 같은 빌드에서 함께 교체한다. 전용 실행기에 `export WINE_KWIN_RESYNC=1`을 추가한다. 전체화면 알림 동작은 변경하지 않는다.

- 실사용 창에서 KWin은 정상 크기를 표시했으나 Wine에는 최소화 상태가 남았다. Win32 좌표만 한 번 맞추면 창을 옮겼을 때 다시 어긋났다. 실제 WM_STATE를 다시 읽은 후에는 창 이동이 정상 반영됐다. 최초 상태 불일치의 유발 조건은 미확인이다.
- ConfigureNotify 또는 _NET_WM_STATE 변경을 처리할 때 Wine의 창 상태가 정상으로 확정되지 않은 경우에만 추가 확인한다. 카카오톡이 소유한 표시 중인 최상위 창 중 최소화 버튼이 있는 창만 대상으로 한다. 자식 창, 도구창, 비활성화 창, 종속 창과 트레이 복원 처리 중인 경우 등은 제외한다.
- Wine의 새 상태 요청이 아직 처리 중이면 첫 300ms는 기다린다. 최소화 응답을 기다리는 중에 정상 복원 통지가 임시 상태로 무시되면 남은 보호 시간에 16ms를 더해 창 소유 스레드에서 한 번 재검사한다. 요청이 완료 또는 교체되거나 창이 파괴되면 예약을 취소한다. X11에서 해당 창이 활성 창이고 실제로 표시되며 WM_STATE가 NormalState인 경우에만 기존 Wine 처리 함수를 통해 상태를 다시 반영한다. 창을 임의로 이동하거나 포커스를 요구하지 않는다.
- 자동 검사에서 복원된 시험 창을 두 차례 옮기고 클릭한다. Win32가 기록한 좌표를 X11의 클릭 좌표와 비교한다. 격리된 가상 KWin에서 kscreen-doctor로 화면을 끈 동안 시험 창을 최소화 상태로 다시 등록하고 복원한 뒤 마우스 입력 없이 Win32 최소화 해제를 확인한다. 이 검사는 bwrap 내부의 임시 세션에서만 실행한다.

## 터치 시 USER32 미구현 예외로 종료되는 문제

카카오톡에 포함된 Qt 6.10.3의 Windows 플러그인이 터치 메시지를 처리하면서 SkipPointerFrameMessages를 호출한다. Wine 11.23의 user32.dll은 이 함수를 내보내지 않아 EXCEPTION_WINE_STUB(0x80000100)으로 종료됐다.

- pointer-frame.patch는 dlls/user32/user32.spec과 misc.c를 수정한다. 두 아키텍처의 전용 user32.dll에 같은 코드를 적용한다. 기존 함수의 번호가 바뀌지 않도록 2805번으로 추가한다. 소스 빌드에서 python-pefile로 양쪽 아키텍처의 2805번이 SkipPointerFrameMessages인지 확인한다. 별도 환경변수는 없다.
- 현재 스레드가 받은 해당 ID의 프레임을 GetPointerFrameInfo로 검증한다. Wine 11.23은 메시지마다 독립된 프레임 번호를 부여하고 프레임당 포인터 한 개를 반환한다. 따라서 현재 프레임에서 더 건너뛸 메시지는 없다. 다른 포인터나 다음 프레임, 손을 떼는 이벤트는 큐에 남긴다.
- 이 구현은 Windows의 여러 포인터를 묶은 프레임 전체를 모사하지 않는다. 새 Wine에서 API가 추가되거나 프레임 생성·조회 방식이 바뀌면 이 패치의 필요성을 다시 검토한다. 소스 형태가 달라지거나 적용에 실패하면 전환 전에 중단한다.
- tests/touch.c는 가상 KWin의 시험 창에서 32·64비트별로 API 내보내기, 유효하지 않은 ID, 다른 스레드 조회 실패, 접점 두 개의 입력 5건 순서와 프레임 보존을 검사한다. 실제 터치스크린, 사용자 대화, 계정이 필요하지 않다.

## 보관 및 장애 대응

- 도구와 원본 패치 파일은 ~/.local/share/kakaotalk-wine-update/에 있다. 명령은 ~/.local/bin/kakaotalk-wine-update에서 연결된다. 폴더 복사본에서 install.sh를 실행하면 기존 명령이 없을 때 설치할 수 있다.
- 새 러너는 ~/.local/opt/kakaotalk-wine-버전-작업번호/에 쌓인다. 각 러너의 source/patch-kit에 사용한 빌드 도구와 패치가 보관된다. 기존 러너를 지우면 원복할 수 없다.
- 작업별 로그, 실행기 사본과 prefix.before는 ~/.local/state/kakaotalk-runner/updates/작업번호/ 아래에 있다. prefix 백업에는 개인 데이터가 포함될 수 있으므로 외부에 공유하지 않는다. 원복 시 기존 백업의 시점 이후 변경분이 자동 병합되지 않는다. --restore-prefix 사용 직전의 데이터는 ~/.local/share/wineprefixes/kakaotalk-before-rollback-작업번호-고유번호/에 남긴다.
- 작업마다 러너와 백업이 추가된다. 임시 빌드 파일은 정상 종료와 일반 오류 시 자동 정리한다. 저장공간이 충분한지 확인한다.
- 실패할 때는 build.log에서 FAILED, error, 호환성 검사 실패를, 가상 화면 시험은 smoke.log 및 session.log를 확인한다. Wine에서 기능이 이미 구현되거나 내부 구조가 바뀌면 패치와 검사 조건을 새 소스에 맞게 검토한다. 기존 드라이버를 다른 Wine에 복사하거나 검증을 생략하지 않는다.
- 전체 소스 빌드와 회귀 시험에는 python, python-pefile, Pillow, python-xlib, python-dbus, python-gobject, xembedsniproxy, bubblewrap, curl, tar, patch, make, gcc, clang, lld, flex, bison, libpng, X11 및 libXi 개발 라이브러리, KWin, kscreen-doctor, XWayland, dbus-run-session 및 Noto Color Emoji가 포함된다. 사용자 도구는 시스템 패키지를 설치하거나 변경하지 않는다.

## 터치스크린 탭과 한 손가락 스크롤

Wine 11.23은 터치 입력이 들어와도 Windows에 터치 장치가 없다고 보고한다. Qt는 이때 터치 장치를 등록하지 않는다. 기존 pointer-frame 패치는 터치 시 미구현 API 예외를 막고, touch-device 패치는 장치 인식을 담당한다.

1. 실행기는 상속받은 WINE_KAKAO_DIRECT_TOUCH를 지우고, 무결성 검사를 통과한 러너의 bin/kakao-touch-device를 시작할 때 한 번 실행한다. XInput 2.2 이상에서 활성화된 하위 포인터 중 마스터에 연결된 직접 터치 장치를 찾는다. 터치패드와 가상 마스터만으로는 활성화하지 않는다. 입력 이벤트를 기록하지 않는다.
2. 감지에 성공하면 전용 프로세스에 WINE_KAKAO_DIRECT_TOUCH=1을 전달한다. 디스플레이가 없거나 조회 실패, 시간 초과, 미감지이면 기본값을 유지한다. 장치를 연결하거나 분리한 후에는 카카오톡을 다시 실행해야 감지 결과가 바뀐다.
3. 두 아키텍처가 공유하는 win32u.so가 SM_DIGITIZER에 NID_READY와 NID_INTEGRATED_TOUCH(0x81)를, SM_MAXIMUMTOUCHES에 1을 반환한다. 단일 접점만 지원한다고 알린다. 핀치 확대나 회전 같은 멀티터치 기능은 검증하지 않았다.
4. 자동 시험은 장치 필터와 가상 KWin에서의 미감지, 옵션 없음·1·0 조건의 32비트와 64비트 GetSystemMetrics 및 GetSystemMetricsForDpi를 확인한다. 실제 카카오톡의 탭과 스크롤은 별도 확인한다.
5. 새 Wine에서 자체 터치 지원이 발견되거나 기존 패치가 맞지 않으면 전환 전에 빌드를 중단한다. 로컬 러너를 준비한 뒤 먼저 kakaotalk-wine-update build로 검증하고, 성공한 경우 카카오톡을 종료한 뒤 kakaotalk-wine-update activate로 바꿀 수 있다.

## 카카오톡 설정 메뉴 클릭 시 포커스 유지

- qt-menu-focus 패치는 전용 실행기의 WINE_QT_MENU_NOFOCUS=1로 켠다. Wine X11 드라이버에서 kakaotalkui.exe의 Qt 6 QWindowPopupSaveBitsOwnDC 클래스 중 WS_POPUP과 WS_EX_NOACTIVATE를 가진 최상위 창을 구별한다. 창 제목, 표시 언어, 위치와 배율을 사용하지 않는다. 같은 특성의 다른 카카오톡 팝업에도 적용된다.
- 창이 표시되기 전 WM_HINTS.input을 False로 유지하고 WM_PROTOCOLS에서 WM_TAKE_FOCUS만 뺀다. 메뉴를 누르는 도중 창 관리자가 키보드 포커스를 옮겨 마우스 버튼을 떼는 이벤트가 본창으로 분리되는 문제를 막는다. Win32 트레이 메뉴, 활성화가 필요한 창, 툴팁의 기존 동작은 유지한다. Wine 가상 데스크톱에는 적용하지 않는다.
- 자동 시험은 별도 가상 KWin에서 조건에 맞는 Qt 모의 창과 일반 창, 활성 가능한 팝업의 WM_PROTOCOLS 및 WM_HINTS를 옵션 유무별로 검사한다. 카카오톡이나 Qt 버전 변경 후에는 설정 클릭, Esc와 메뉴 바깥 클릭, 트레이와 터치 동작을 확인한다.
- 카카오톡 전용 규칙 ‘카카오톡 컨텍스트 메뉴 클릭 시 포커스 유지’는 이 버전에서 대체할 수 있다. 업데이트 도구는 사용자 KDE 설정 파일을 수정하지 않는다. 이전 러너로 원복할 때 이 규칙이 필요할 수 있다. 당시 조건은 wmclass=kakaotalkui.exe, title=컨텍스트 메뉴, 둘 다 정확히 일치, 포커스 수락을 강제로 끄기다. 다른 창 규칙은 유지한다.

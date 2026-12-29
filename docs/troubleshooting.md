# 자주 발생하는 문제

## 설치가 중단될 때

- **실행 조건**은 관리 도구 압축을 푼 폴더에서 `python3 -I deps.py --check-deps`로 확인하세요. 저장소 최상위에서는 `./install.sh --check-deps`를 사용합니다. 소스 빌드는 `./install.sh --check-build-deps`도 실행하세요. GNOME에서도 가상 KWin과 XWayland, Python Pillow 등이 필요합니다. 일반 사용자로 로그인한 그래픽 세션에서 설치합니다.
- **설치 파일 해시 불일치**는 카카오 배포 파일이 교체된 경우에도 발생합니다. 자동 실행을 중단하고 버전과 출처를 다시 확인하세요. 등록된 버전에 맞는 도구를 기다리거나, 공식 로컬 파일의 해시를 별도로 신뢰할 근거가 있을 때만 `--installer /path/to/KakaoTalk_Setup.exe --installer-sha256 '<확인한 값>'`을 함께 사용합니다. 오류에 출력된 값만 복사해 넣지 마세요.
- **관리 도구 파일 오류**가 나오면 임의로 체크섬을 갱신하지 말고 원본을 새 폴더에 준비하세요. 같은 버전의 정상 도구만 설치돼 있다면 처음 설치 명령을 다시 실행할 수 있습니다. [도구만 남은 경우 복구](../updater/README.md#관리-도구-갱신)도 참고하세요.
- **기존 설치 감지**는 사용자 데이터 보호를 위한 중단입니다. 기존 prefix나 러너를 지우지 마세요. 이전 pacman 기반 환경은 당시 관리 도구를 사용합니다.
- **러너와 관리 도구 불일치**가 나오면 Wine 버전, 패치 구성과 릴리스 출처를 확인합니다. 같은 Wine 버전이라도 패치 식별값이 다를 수 있습니다.

### 첫 설치가 중단되고 prefix만 남았을 때

`recover`는 러너 전환을 복구합니다. 최초 설치 도중 전용 폴더(prefix)를 옮긴 직후에 중단되면 등록이 끝나지 않아 `repair`도 실행되지 않을 수 있습니다.

1. 카카오톡과 전용 Wine을 종료합니다. 기존 사용 기록이 있거나 처음 설치하던 폴더인지 확실하지 않으면 여기서 멈추고 폴더와 기록을 보존하세요.
2. `~/.local/share/wineprefixes/kakaotalk/.kakaotalk-install`에 적힌 작업 번호로 `~/.local/state/kakaotalk-runner/updates/작업번호/`의 `install.json`과 `initial`을 찾습니다. 두 파일이 없거나 작업 번호가 이번 설치와 다르면 멈추세요.
3. `~/.local/state/kakaotalk-runner/installation.json`이나 `updates/` 아래 `current`, `ready`, `transition.json`이 있으면 이동하지 마세요. `~/.local/bin/kakaotalk-wine`이나 `~/.local/share/applications/kakaotalk-wine.desktop`이 이미 있어도 이 절차를 중단하세요.
4. 위 조건을 모두 확인했고 한 번도 사용하지 않은 새 설치라면 파일 관리자에서 `~/.local/share/wineprefixes/kakaotalk` 폴더 전체를 **본인만 접근할 수 있는 새 보관 폴더**로 옮기세요. 관리 도구와 작업 기록은 그대로 두고 같은 버전으로 처음 설치 명령을 다시 실행하세요. 보관한 데이터는 자동으로 합쳐지지 않습니다.

## 실행과 화면

1. `~/.local/bin/kakaotalk-wine-update doctor`와 `~/.local/bin/kakaotalk-wine-update status`로 환경과 러너를 확인하세요. 경로가 담긴 전체 출력을 공개하지 마세요.
2. 앱 메뉴에 바로가기가 사라졌다면 트레이에서 종료 후 `~/.local/bin/kakaotalk-wine-update repair`를 실행하세요. 사용자가 수정한 파일은 유지합니다.
3. 로그인 창이 열리지 않으면 세션 종류, XWayland와 그래픽 환경을 확인하세요. [개발자용 지연 진단](../CONTRIBUTING.md#로그인-창이-뜨지-않을-때)은 격리 시험에서만 사용합니다.
4. 한글이 늦게 표시되면 Fcitx5의 XIM 설정 중 UseOnTheSpot을 확인하세요. 설정 변경은 다른 XIM 앱에도 적용됩니다. 이모지에는 Noto Color Emoji, 기호에는 DejaVu Sans가 필요합니다.
5. KDE 창 동작을 비교하려면 앱 종료 후 `KAKAO_WINE_PROFILE=generic kakaotalk-wine`으로 한 번 실행하세요. GNOME 트레이 동작은 설치한 확장에 따라 다를 수 있습니다.

## 전환 대기가 남았을 때

1. 트레이에서 카카오톡을 종료하고 `kakaotalk-wine status`를 확인합니다. **전환 가능**이면 `kakaotalk-wine activate`로 적용하거나 `kakaotalk-wine cancel`로 대기만 취소합니다.
2. 기준 실행기나 도구가 달라졌거나 중단된 전환 기록이 있으면 `kakaotalk-wine recover`를 실행합니다. 미완료 전환이 있으면 실행기 교체 전에는 관리 도구와 prefix를 이전 조합으로 되돌리고, 교체 후에는 남은 기록을 완성합니다. 구버전 도구가 남아 있으면 전환에 사용한 새 프로젝트 폴더에서 `python3 -I updater/update.py recover`를 사용하세요. 전환 기록이 없을 때는 무효인 대기만 해제합니다. 복구한 뒤 `status`를 다시 확인하세요.
3. 확인되지 않은 설치, 손상된 기록, 전원 손실 후 상태 불일치가 보고되면 자동 복구가 보장되지 않습니다. 기존 실행기와 전환 기록, prefix, 이전 도구를 먼저 보존하세요. 새 명령은 새 관리 도구와 실행기에서 사용할 수 있습니다.

`~/.local/state/kakaotalk-runner/updates/transition.json`을 직접 지우지 마세요. 프로세스가 중단되면 작업 폴더에 `.kakao-copy-*`나 `interrupted-*` 복사본이 남을 수 있습니다. 복구가 거부되면 같은 경로의 작업 기록과 전용 prefix, `~/.local/share/.kakaotalk-tool-*` 및 원복 직전 데이터까지 별도 보관하세요. 어떤 복사본이 최신인지 확인하기 전에는 재설치나 폴더 교체를 중단하세요.

## 실행 파일이 사라졌을 때

1. 카카오톡과 전용 Wine을 닫고 `kakaotalk-wine status`를 확인하세요. 미완료 전환은 위 복구 절차를 따르세요. 실행 파일이 없어도 `kakaotalk-wine cancel`로 대기만 해제할 수 있습니다. 작업 기록과 러너는 남습니다. 정상 설치는 `kakaotalk-wine uninstall --yes`를 사용합니다.
2. `KakaoTalkUI.exe`만 사라졌다면 [설치 표식과 보관 조건](../updater/README.md#실행-파일이-사라졌을-때)을 확인한 뒤 `kakaotalk-wine uninstall --archive-damaged --yes`를 실행합니다. 실행기 자체가 없다면 `kakaotalk-wine-update uninstall --archive-damaged --yes`를 사용합니다.
3. 출력된 `uninstalled-*` 경로에 데이터가 남았는지 확인하고 [새로 설치](../README.md#처음-설치하기)합니다. 데이터가 자동으로 이전되지는 않습니다. 표식이 없는 예전 설치나 직접 수정한 바로가기가 있으면 자동 처리를 중단합니다. 원본을 남기고 백업을 먼저 확인하세요.

## 원복이 중단될 때

카카오톡과 전용 Wine을 완전히 종료하세요. `kakaotalk-wine rollback`은 레지스트리나 업데이트 기록이 백업 시점과 다르면 중단됩니다. 대화를 보내지 않고 로그인 창만 열었을 때도 발생할 수 있습니다. 이 검사는 모든 사용자 파일을 비교하지 않습니다.

`prefix가 변경됐습니다`라는 메시지에서 말하는 프리픽스(prefix)는 카카오톡 프로그램과 사용자 데이터가 들어 있는 전용 폴더입니다. 지금 상태를 유지하려면 복원을 진행하지 마세요. 이전 시점으로 되돌리기 전에 현재 폴더와 백업을 관리 경로 밖에 복사해 두세요.

`kakaotalk-wine rollback --restore-prefix`는 백업 시점으로 데이터를 되돌리는 명령입니다. 정상적으로 끝나면 원복 직전 prefix는 `~/.local/share/wineprefixes/kakaotalk-before-rollback-작업번호-고유번호`에 남습니다. 이후 변경 내용은 자동으로 합쳐지지 않습니다. 설치 해제 후 데이터도 남으므로 백업 폴더를 외부에 공유하지 마세요.

저장 공간이나 파일 시스템 오류가 발생하면 작업 기록과 백업을 먼저 보존하세요. 이전 도구가 담긴 `~/.local/share/.kakaotalk-tool-*` 폴더와 전환 기록, 이전 러너가 원복에 필요합니다. [민감한 자료 취급](../SECURITY.md)을 확인하세요.

원복을 바로 다시 실행하면 한 단계 더 과거로 돌아갈 수 있습니다. 먼저 `status`를 확인하고, 미완료 전환이 있으면 오류 원인을 해결한 뒤 `recover`를 실행하세요. `status`로 현재 러너를 다시 확인한 뒤에만 다음 동작을 결정하세요. 기존 보관 경로는 덮어쓰지 않습니다. 이전 버전에서 남긴 폴더를 포함해 `kakaotalk-before-rollback-*`을 임의로 삭제하지 마세요.

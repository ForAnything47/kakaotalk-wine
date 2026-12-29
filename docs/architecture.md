# 프로젝트 구조와 실행 흐름

[처음 설치](../README.md#처음-설치하기) · [기여 절차](../CONTRIBUTING.md) · [기능별 패치](../updater/docs/patches.md)

## 어디를 수정하면 되나요?

| 작업 | 시작할 파일 | 확인할 내용 |
|---|---|---|
| 설치 옵션과 환경 검사 | [루트 설치기](../install.sh), [의존성 검사](../updater/deps.py) | 저장소의 설치기가 관리 도구에 넘기는 인수 |
| 관리 도구 설치 | [설치 스크립트](../updater/install.sh), [파일 목록](../updater/inventory.py) | 기존 경로 보호, 실행 권한, 설치 파일 검증 |
| 카카오톡 설치와 제거 | [installer.py](../updater/installer.py) | 전용 폴더 초기화, 설치 확인, 바로가기와 보관 |
| 패치 추가 | [series](../updater/series), [patchset.py](../updater/patchset.py) | 적용 순서와 선행 조건 |
| Wine 빌드와 러너 가져오기 | [full-build.sh](../updater/full-build.sh), [runner.py](../updater/runner.py) | 전체 빌드, 지원 버전, 패치 식별값과 실행 파일 검증 |
| 실행과 환경별 옵션 | [실행기 템플릿](../updater/launcher.sh.in) | KDE·GNOME 구분, 터치 장치 감지와 환경변수 |
| 전환과 복원 | [update.py](../updater/update.py), [upgrade.py](../updater/upgrade.py) | 러너 전환 기록과 관리 도구 교체 |
| 파일 정리와 완전 삭제 | [cleanup.py](../updater/cleanup.py), [검사](../tools/check-cleanup.py) | 설치 기록 대조, 원복 경로 보호, 미리보기 및 삭제 |
| 패키지와 시험 | [Makefile](../Makefile), [tools](../tools) | 관리 도구 묶음, 가상 KWin, [VirtualBox](../tools/virtualbox/run.sh)와 [KVM](../tools/kvm/run.sh) 시험 |

## 어떤 명령이 어디로 이어지나요?

```text
처음 설치
  프로젝트 루트의 install.sh
    └─ updater/install.sh --setup      ← 압축본에서는 여기서 시작
         └─ update.py install
              ├─ runner.py             러너 검증 또는 소스 빌드
              └─ installer.py          앱 설치와 실행기 등록

설치 후
  kakaotalk-wine                       실행기
    ├─ 인수 없이 실행                  전용 Wine으로 카카오톡 시작
    ├─ update                          관리 도구의 apply 명령
    ├─ rollback                        직전 전환 기록으로 복구
    └─ upgrade-tool                    지정한 새 소스의 관리 도구 호출
```

## 설치부터 실행까지

1. 프로젝트 루트의 `install.sh`가 일반 설치 명령에 `--setup`을 붙여 `updater/install.sh`로 전달합니다. 관리 도구 압축본은 이 두 번째 스크립트부터 시작하므로 옵션을 직접 지정합니다.
2. 설치기는 파일 목록과 체크섬을 확인하고 사용자 홈에 도구를 설치합니다. `update.py install`이 검증된 러너를 가져오거나 등록된 Wine 원본을 빌드합니다.
3. 직접 빌드할 때 [series](../updater/series)에 적힌 순서로 패치를 적용합니다. 기능별 폴더 번호와 순서가 다릅니다. 예를 들어 `window-resync`는 `tray-activation`에서 추가한 필드를 사용합니다.
4. 전용 프리픽스에 글꼴·배율 등을 설정한 뒤 카카오톡을 설치합니다. 실행 파일이 확인되면 전용 실행기와 앱 메뉴 항목을 등록합니다.
5. 이후 앱을 시작하면 실행기가 선택한 Wine 로더와 서버, 프리픽스를 지정합니다. X11 또는 XWayland와 OpenGL을 사용합니다. 매번 직접 터치 장치를 검사하고, KDE에서는 KWin 보정을 추가로 켭니다.

## 사용자 홈에 남는 파일

| 위치 | 용도 |
|---|---|
| `~/.local/bin/kakaotalk-wine` | 실행기와 관리 명령 진입점 |
| `~/.local/bin/kakaotalk-wine-update` | 관리 도구로 연결되는 명령 |
| `~/.local/share/kakaotalk-wine-update/` | 설치된 관리 도구와 패치 |
| `~/.local/opt/kakaotalk-wine-*/` | 버전별 실행 환경과 빌드 당시의 패치 기록 |
| `~/.local/share/wineprefixes/kakaotalk/` | 카카오톡과 사용자별 설정·데이터 |
| `~/.local/state/kakaotalk-runner/updates/` | 전환 대기·현재 기록, 작업별 로그와 백업 |

## 업데이트와 원복

`build`는 별도 러너를 준비하고 `activate`는 프리픽스를 백업한 뒤 실행기를 전환합니다. `update`는 두 과정을 이어서 수행합니다. `upgrade-tool`은 새 관리 도구와 러너를 함께 교체하며 이전 도구도 보관합니다. 전환 후 처음 실행하면 Wine이 프리픽스의 모듈을 갱신합니다.

`rollback`은 전환 기록에서 이전 실행기를 찾습니다. 도구를 함께 전환했다면 이전 도구도 복구합니다. 레지스트리 등 검사 대상이 달라졌다면 [원복 안내](troubleshooting.md#원복이-중단될-때)를 먼저 읽으세요. 이전 러너와 백업은 원복에 필요하며, 백업에는 개인 데이터가 포함될 수 있습니다.

## 개발 중 검증

[빠른 검사](../CONTRIBUTING.md#검사-순서)로 시작해 변경 범위에 따라 [격리 설치와 전환 시험](../CONTRIBUTING.md#신규-설치부터-원복까지-시험)을 추가하세요. `updater/`의 README도 관리 도구에 포함됩니다. 문서만 바뀌어도 도구 체크섬이 달라질 수 있습니다. 이미 검증한 배포 후보는 그대로 보관하고 새 압축본을 별도로 검증하세요.

## 전환 실패와 배포 경계

- 백업과 복원은 대상과 같은 파일 시스템의 임시 디렉터리에 먼저 복사합니다. 복원 시 고유한 보관 이름을 확보하고 현재 prefix와 디렉터리를 교환합니다. 실행기나 이력 기록에 실패하면 역순으로 복구하며, 역교환을 확인하지 못한 사본은 보존합니다.
- 대기 정보는 실행기와 러너의 기록을 대조합니다. 성공한 원복은 이전 상태를 기준으로 만든 대기까지 해제합니다. `cancel`과 `recover`는 사용자 데이터를 지우지 않습니다. 전원 손실 후 임의의 부분 상태까지 복구하는 기능은 제공하지 않습니다.
- [빌드 도구](../tools/verify.py)가 빌드 출처를 기록하고 [배포 도구](../tools/release.py)가 커밋과 대응 소스, 관리 도구, 러너를 대조합니다. [배포 절차](releasing.md)에 후보와 개발 파일의 위치를 구분했습니다.

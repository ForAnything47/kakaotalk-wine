# 배포 준비

이 문서는 로컬 검증과 배포 후보 작성 절차입니다. 자동 업로드나 키 생성은 하지 않습니다.

## 소스 검토

1. 깨끗한 체크아웃에서 커밋, 작성자, 추적 파일과 변경 이력을 확인합니다. 개인 경로, 설치 파일, 로그, ISO, 백업, 서명 개인키와 사용자 데이터가 포함되지 않아야 합니다.
2. [변경 이력](../CHANGELOG.md), [출처](../NOTICE.md), [라이선스 범위](../LICENSE)와 각 구성 요소의 고지를 확인합니다. 지원 버전과 실제 검증 범위를 README에 반영합니다.
3. 변경된 패치, 선행 조건과 설치 목록을 검토합니다. 의도한 변경에 한해 개발자가 make refresh로 목록을 갱신한 뒤 차이를 검토하고 커밋합니다. 배포 검증 단계에서는 목록을 재생성하지 않습니다.

```sh
git status --short
git diff --check
make check-public check-native check-install check-release package
(cd dist/development && sha256sum -c kakaotalk-wine-update.tar.gz.sha256)
tar -tzf dist/development/kakaotalk-wine-update.tar.gz
```

## 러너와 대응 소스

[범용 빌드 절차](../CONTRIBUTING.md#ubuntu-2204-기준으로-빌드하기)를 따릅니다. 동일한 리비전을 다시 사용하지 마세요. 시험용으로 조합한 러너와 dist/testing, notice.exe는 배포 대상에서 제외합니다.

- 커밋 ID, 러너 리비전, Wine 버전과 원본 SHA-256, release.json의 패치 식별값, jammy.lock의 SHA-256, 빌드 옵션, glibc 하한을 기록합니다. 발행할 관리 도구, 실행용 러너와 대응 소스의 파일명 및 해시를 함께 관리합니다.
- 러너와 그 빌드의 전체 대응 소스, 원본 고지, 설치 도구를 한 위치에서 구할 수 있도록 준비합니다. 실행용 파일만 바꿔 끼우지 마세요. 제삼자 재배포 조건도 확인합니다.
- [신규 설치와 원복](../CONTRIBUTING.md#신규-설치부터-원복까지-시험), [이전 도구와의 전환](../CONTRIBUTING.md#관리-도구-교체-시험), [VirtualBox 환경별 시험](../CONTRIBUTING.md#virtualbox에서-설치와-원복-시험하기), [KVM 라이브 세션 시험](../CONTRIBUTING.md#kvm에서-설치와-원복-시험하기)을 구분해 기록합니다. 로그인, 물리 장치, 실제 GPU 등 시험하지 않은 항목도 표시합니다.
- 배포 서명은 별도로 관리하는 발행자 키를 사용합니다. [서명 및 검증 방법](../updater/README.md#일반적인-사용)을 참고하세요. 독립적으로 확인 가능한 키 또는 해시의 전달 경로를 마련하기 전에는 발행자 확인을 보장하지 않습니다.

## 공개 전 최종 확인

공개될 정확한 태그의 파일을 새 임시 홈에서 설치해 문서 명령을 재확인합니다. 이슈 양식과 비공개 연락 경로도 확인합니다. 자동 검사는 도구 패키지와 임시 홈을 다루며 Wine 전체 빌드나 실기기 검증을 대체하지 않습니다.

## 버전별 후보 생성

`make package`는 개발 중인 관리 도구만 `dist/development/`에 생성합니다. 과거 결과물과 버전별 후보는 그대로 유지합니다. `make check-release`는 임시 디렉터리에서 소형 모의 입력으로 후보 생성과 파일 혼합 거부를 확인합니다. 실제 배포 후보가 만들어지지는 않습니다.

1. Git에서 추적하는 파일과 미등록 파일을 검토하고 변경을 커밋합니다. 깨끗한 저장소에서 [기준 빌드 절차](../CONTRIBUTING.md#ubuntu-2204-기준으로-빌드하기)에 따라 `WINE_SYSROOT`와 `WINE_ARCHIVE`를 지정합니다.
2. 아래 리비전과 버전은 예시입니다. 매번 사용하지 않은 값을 선택합니다. 검증한 같은 커밋에서 생성과 확인을 진행하세요.

```sh
make runner JOBS=6 UNIX_OPT=2 REVISION=jammy-v1-0-0-rc2-clipboard
make release VERSION=v1.0.0-rc.2 REVISION=jammy-v1-0-0-rc2-clipboard
make verify-release VERSION=v1.0.0-rc.2
```

깨끗한 Git 커밋에서 고정된 Jammy 기준 환경과 최적화 수준 2로 새로 빌드한 경우에만 러너 옆에 `build-record.json`이 생성됩니다. 이 기록은 검사에 필요한 로컬 파일입니다. 이전 빌드, `--stage` 재사용, 최적화 수준 1은 배포 후보에 쓰지 않습니다. 예전 파일에 기록을 임의로 추가하지 마세요.

`VERSION`은 프로젝트의 배포 버전이고 `REVISION`은 빌드 식별자입니다. 빌드 작업 폴더는 Wine 버전과 식별자로 구분합니다. `make release`는 검증한 파일의 이름을 바꿔 `dist/releases/v1.0.0-rc.2/`에 복사합니다.

- `kakaotalk-wine-1.0.0-rc.2-x86_64.tar.gz` — 실행용 러너
- `kakaotalk-wine-1.0.0-rc.2-source.tar.gz` — 패치가 적용된 전체 대응 소스
- `kakaotalk-wine-update.tar.gz` — 관리 도구
- `manifest.json`, `SHA256SUMS` — 빌드 기록과 파일별 해시

README에 표기한 버전과 러너 파일명, 관리 도구 해시가 실제 배포 파일과 일치하는지 확인하세요. 커밋과 Wine 버전, 원본·패치·기준 환경의 식별값, 리비전, 최적화 수준과 파일별 해시를 검사합니다. 후보가 이미 존재하거나 파일이 맞지 않으면 중단합니다. 버전 검증에 사용한 같은 Git 커밋에서 다시 검사하세요.

### 선택적 서명

서명하지 않은 검사는 파일 일치만 확인합니다. 발행자 키를 별도 관리하고 공개키의 신뢰 경로를 준비한 뒤에만 아래 예시를 사용하세요. 개인키는 프로젝트 외부에 둡니다. 저장소와 검증 도구는 키를 생성하거나 서명을 자동으로 발행하지 않습니다.

```sh
dir=dist/releases/v1.0.0-rc.2
openssl dgst -sha256 -sign "$KEY" -out "$dir/SHA256SUMS.sig" "$dir/SHA256SUMS"
make verify-release VERSION=v1.0.0-rc.2 PUBLIC_KEY=/path/to/publisher-public.pem
```

서명된 후보는 공개키가 있어야 확인할 수 있습니다. 목록 서명은 설치기의 개별 러너 서명과 구분합니다. 목록 서명을 먼저 검증한 후 러너에 해당하는 해시를 설치기의 `--runner-sha256`에 지정하세요. 확인한 목록 서명 자체를 설치기의 `--signature`로 넘기지 마세요.

`make check-public`은 대응 소스 파일 목록과 GitHub 설정 파일을 기준으로 추적 파일과 무시되지 않은 미등록 파일의 경로를 대조합니다. 체크아웃에서 빠진 파일과 추가 파일을 확인하고, `git status --short --untracked-files=all`로 미커밋 변경을 별도 확인하세요. 기존 후보는 해당 버전의 원래 커밋에서 검증합니다. 현재 소스나 문서를 기존 후보에 덮어쓰지 마세요.

### GitHub 공개 시 확인

- 소개 예시로 “Linux에서 Windows용 카카오톡을 실행하기 위한 비공식 Wine 패치와 설치·원복 도구”를 사용하고 주제는 `wine`, `linux`, `kakaotalk`, `kde`, `gnome`을 검토합니다.
- [민감한 문제 안내](../SECURITY.md)에 따라 실제 비공개 접수 경로를 확인합니다. 비공개 접수가 활성화되기 전에는 개인 자료를 공개 이슈에 올리지 않습니다.
- 최종 배포 파일을 기준으로 VM 시험 결과와 제한 사항, 대응 소스와 고지를 확인합니다. 후보 생성이나 로컬 서명 확인은 GitHub 저장소, 태그, 릴리스를 만들지 않습니다.

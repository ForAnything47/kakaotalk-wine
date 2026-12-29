PYTHON ?= python3
.PHONY: check check-native package refresh verify lifecycle check-install

check:
	$(PYTHON) -I tools/check-docs.py
	$(PYTHON) -I tools/kit.py check

check-native: check
	@set -eu; tmp=$$(mktemp -d); trap 'rm -f "$$tmp/direct"; rmdir "$$tmp"' EXIT; \
	$(CC) -Wall -Wextra -O2 updater/tests/direct.c -o "$$tmp/direct"; \
	"$$tmp/direct"; echo "PASS direct touch filter"

package:
	$(PYTHON) -I tools/kit.py package

refresh:
	$(PYTHON) -I tools/kit.py refresh

verify: check
	$(PYTHON) -I tools/verify.py

check-install: check
	$(PYTHON) -I tools/check-docs.py --test-install
	$(PYTHON) -I tools/check-login1.py
	$(PYTHON) -I tools/check-kvm.py
	$(PYTHON) -I tools/check-install.py
	$(PYTHON) -I tools/check-portable.py
	$(PYTHON) -I tools/check-upgrade.py
	$(PYTHON) -I tools/check-recovery.py
	$(PYTHON) -I tools/check-cleanup.py

lifecycle: check
	bash tools/lifecycle.sh

.PHONY: check-startup
check-startup:
	bash tools/lifecycle.sh --diagnostics

.PHONY: runner
runner: check
	$(PYTHON) -I tools/verify.py --output dist

.PHONY: release verify-release check-release
release: check
	$(PYTHON) -I tools/release.py release

verify-release:
	$(PYTHON) -I tools/release.py verify-release

check-release:
	$(PYTHON) -I tools/check-release.py

.PHONY: check-public
check-public:
	$(PYTHON) -I tools/check-public.py

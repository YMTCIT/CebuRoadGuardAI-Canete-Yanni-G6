# PD3 Branch and pull request workflow

Use the existing public repository `https://github.com/YMTCIT/CebuRoadGuardAI-Canete-Yanni-G6`.
Do not force-push, delete feature branches, or commit directly to `main`.
No PR has been created automatically by the downloadable ZIPs.

Start in PowerShell from the folder containing `manage.py`. Preserve your private `.env`.
Review any local changes with `git status` before switching branches.

## PR 1 - fix/iss-01-pd2-regression

```powershell
git fetch origin
git switch develop
git pull --ff-only origin develop
git switch -c fix/iss-01-pd2-regression
Expand-Archive -Path "$env:USERPROFILE\Downloads\CebuRoadGuardAI-PD3-PR1-Regression-Fix.zip" -DestinationPath . -Force
$env:ROADGUARD_TEST_SQLITE="1"
python manage.py test
Remove-Item Env:ROADGUARD_TEST_SQLITE
git diff --check
git status
git check-ignore -v .env
git add accounts/ roadguard/ violations/ templates/ static/ requirements.txt
git diff --cached --name-only
git commit -m "fix: reconcile PD2 templates routes and review logic"
git push -u origin fix/iss-01-pd2-regression
```
Open a pull request into `develop`, review and merge it. Retain the branch.

## PR 2 - hardening/access-and-errors

```powershell
git switch develop
git pull --ff-only origin develop
git switch -c hardening/access-and-errors
Expand-Archive -Path "$env:USERPROFILE\Downloads\CebuRoadGuardAI-PD3-PR2-Security-Hardening.zip" -DestinationPath . -Force
python manage.py test
git diff --check
git add roadguard/ violations/ templates/
git diff --cached --name-only
git commit -m "hardening: handle invalid requests and protect data integrity"
git push -u origin hardening/access-and-errors
```
Open a second pull request into `develop`, review and merge it. Retain the branch.

## PR 3 - test/violation-regressions

```powershell
git switch develop
git pull --ff-only origin develop
git switch -c test/violation-regressions
Expand-Archive -Path "$env:USERPROFILE\Downloads\CebuRoadGuardAI-PD3-PR3-Tests-And-Report.zip" -DestinationPath . -Force
python manage.py test
$env:ROADGUARD_TEST_SQLITE="1"
python manage.py makemigrations --check --dry-run
Remove-Item Env:ROADGUARD_TEST_SQLITE
git diff --check
git add README.md violations/test_hardening.py docs/
git diff --cached --name-only
git commit -m "test: cover PD3 security validation and transaction regressions"
git push -u origin test/violation-regressions
```
Open the third pull request into `develop`, review and merge it. Retain the branch.

## Release

```powershell
git switch develop
git pull --ff-only origin develop
python manage.py test
python manage.py check
python manage.py migrate
```

Manually verify Supabase CRUD, login, role access, alerts and error pages.
Create a pull request from `develop` into `main`; merge only after verification.
Then `git switch main` and `git pull --ff-only origin main`.

Before final report submission, update the **existing template cells only** with real PD3
PR links, real test-only accounts (never personal passwords), and your own screenshots.
Save/commit `docs/CebuRoadGuardAI-Canete-Yanni-G6-PD3.pdf` through a reviewed PR.

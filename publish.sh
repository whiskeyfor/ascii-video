#!/usr/bin/env bash
# Публикация на GitHub БЕЗ токенов и без ввода логина:
# авторизация идёт через браузер, дальше всё само.
#
#   bash publish.sh
#
set -e
cd "$(dirname "$0")"

echo "=== публикация ascii-video на GitHub ==="
echo

# 1. gh установлен?
if ! command -v gh >/dev/null 2>&1; then
  echo "Нужен GitHub CLI (пакет github-cli). Установить?"
  read -r -p "[Enter] — да, ставим / Ctrl+C — выйти: " _
  sudo pacman -S --needed --noconfirm github-cli
fi

# 2. авторизация в браузере (один раз на всю машину)
if ! gh auth status >/dev/null 2>&1; then
  echo
  echo "Сейчас откроется браузер. Войди в свой аккаунт GitHub и нажми"
  echo "«Authorize». После этого вернись в терминал — всё продолжится само."
  echo
  gh auth login --web --git-protocol https
  echo
fi

GH_USER=$(gh api user --jq .login)
echo "• вошёл как: $GH_USER"

# 3. подставляем ник в ссылки, если остались заглушки
if grep -rEl "your-name|ваш-ник" . --include="*.md" --include="*.toml" >/dev/null 2>&1; then
  grep -rEl "your-name|ваш-ник" . --include="*.md" --include="*.toml" \
    | while read -r f; do
        sed -i.bak -e "s/your-name/$GH_USER/g" -e "s/ваш-ник/$GH_USER/g" "$f" && rm -f "$f.bak"
      done
  echo "• ссылки в README и pyproject обновлены на $GH_USER"
else
  echo "• ссылки уже указывают на $GH_USER"
fi

# 4. репозиторий на GitHub (создастся, если ещё нет)
if git ls-remote "https://github.com/$GH_USER/ascii-video.git" >/dev/null 2>&1; then
  echo "• репозиторий уже есть"
else
  gh repo create ascii-video --public \
    --description "Video → colored ASCII animation with audio. Python + OpenCV + ffmpeg" \
    --homepage "https://github.com/$GH_USER/ascii-video" >/dev/null
  echo "• репозиторий создан: https://github.com/$GH_USER/ascii-video"
fi

# 5. коммит и пуш
if [ ! -d .git ]; then
  git init -q
fi
git branch -M main
git add .
if git diff --cached --quiet; then
  echo "• новых изменений нет"
else
  git -c user.name="$GH_USER" -c user.email="$GH_USER@users.noreply.github.com" \
      commit -qm "feat: video to colored ASCII animation with audio"
  echo "• коммит создан"
fi

git remote remove origin 2>/dev/null || true
git remote add origin "https://github.com/$GH_USER/ascii-video.git"

# gh уже авторизован — он сам подставит креды, ничего спрашивать не будет
gh auth setup-git
git push -u origin main

echo
echo "=============================================="
echo "  Готово: https://github.com/$GH_USER/ascii-video"
echo "=============================================="
echo
echo "Красивая страница (необязательно):"
echo "  Settings → Pages → Branch: main, папка /docs → Save"

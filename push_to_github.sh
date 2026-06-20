#!/bin/bash
# Run this from the Shell tab: bash push_to_github.sh
set -e

GH_USER="joshuaozioma26-arch"
GH_REPO="lovepingmatch"
GH_TOKEN="$GITHUB_PERSONAL_ACCESS_TOKEN"

if [ -z "$GH_TOKEN" ]; then
  echo "ERROR: GITHUB_PERSONAL_ACCESS_TOKEN secret is not set."
  exit 1
fi

echo "Configuring git..."
git config user.email "bot@lovepingmatch.com"
git config user.name "LovePing Match"

echo "Setting remote..."
git remote remove github 2>/dev/null || true
git remote add github "https://${GH_USER}:${GH_TOKEN}@github.com/${GH_USER}/${GH_REPO}.git"

echo "Staging files..."
git add -A

echo "Committing..."
git diff --cached --quiet && echo "Nothing new to commit." || git commit -m "Fix: add missing columns migration for existing SQLite deployments"

echo "Pushing to GitHub..."
git push github main

echo ""
echo "Done! View your repo at: https://github.com/${GH_USER}/${GH_REPO}"
echo "Redeploy on Render.com to apply the fix."

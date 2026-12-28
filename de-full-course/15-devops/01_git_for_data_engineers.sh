# DevOps for Data Engineering · Module 1: Why DevOps for data engineers, and Git from the first commit
# The code from the video, in the order it is shown.

# ---- Create the repository
git init -b main
git status

# ---- The first commit
git add .
git commit -m "Add order cleaning rules and .gitignore"
git log
git ls-files

# ---- Work on a branch
git switch -c feature/normalize-email
git branch

# ---- Review the diff, commit, merge
git diff --stat
git commit -am "Add normalize_email: trim, lowercase, empty -> None"
git switch main
git merge --no-ff feature/normalize-email
git log --graph


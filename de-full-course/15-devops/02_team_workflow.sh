# DevOps for Data Engineering · Module 2: Pull requests, branching strategies, merge conflicts and rebase
# The code from the video, in the order it is shown.

# ---- Three branches, waiting to merge
git branch
git log --all --graph

# ---- First merge: no problem
git merge --no-ff feature/round-amounts

# ---- Second merge: CONFLICT
git merge --no-ff fix/strip-currency

# ---- Read the conflict markers
cat shopflow/clean.py

# ---- Finish the merge
git add shopflow/clean.py
git commit
git log --graph

# ---- Rebase the last branch onto main
git switch feature/order-status
git rebase main
git log --graph


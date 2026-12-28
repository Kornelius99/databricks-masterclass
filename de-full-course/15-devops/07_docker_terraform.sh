# DevOps for Data Engineering · Module 7: Containers and infrastructure as code: Docker and Terraform for data platforms
# The code from the video, in the order it is shown.

# ---- The workflow: plan in the PR, apply after merge
# (shown, not run) Shown in the video, not run.
# terraform fmt -check && terraform validate        # CI: style + syntax
# 
# terraform plan -var-file=envs/prod.tfvars -out=prod.plan
# # Plan: 6 to add, 0 to change, 0 to destroy.     ← posted as a PR comment
# 
# terraform apply prod.plan                          # after approval, from CI only


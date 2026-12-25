"""A small, honest MODEL of how ADLS Gen2 decides access (simplified from Microsoft's documented order).
1) Azure RBAC data roles are checked first. If one grants the action at a scope covering the path, allow.
2) Otherwise POSIX-style ACLs are checked: execute (x) on EVERY parent directory, plus r (read) or w (write) on the target.
3) Otherwise deny with AuthorizationPermissionMismatch.
Control-plane roles (Owner, Contributor, Reader) never grant data access by themselves."""
DATA_ROLES = {"Storage Blob Data Reader": {"read"},
              "Storage Blob Data Contributor": {"read", "write", "delete"},
              "Storage Blob Data Owner": {"read", "write", "delete", "acl"}}

def covers(scope, container, path):
    s = scope.strip("/").split("/")
    want = [container] + path.strip("/").split("/")
    return s == [""] or want[:len(s)] == s       # "" = whole storage account

def check(identity, action, container, path, rbac, acls):
    """identity: name; rbac: [(identity, role, scope)]; acls: {(container, path): {identity: 'rwx'}}."""
    for who, role, scope in rbac:
        if who == identity and action in DATA_ROLES.get(role, set()) and covers(scope, container, path):
            return f"ALLOW  via RBAC: {role} @ /{scope}"
    ctl = [r for w, r, _ in rbac if w == identity and r not in DATA_ROLES]
    hint = f"  (has '{ctl[0]}': control plane only)" if ctl else ""
    parts = path.strip("/").split("/")
    for i in range(len(parts) - 1 + 1):        # root + each parent directory needs x
        d = "/".join(parts[:i])
        if "x" not in acls.get((container, d), {}).get(identity, ""):
            return f"403 AuthorizationPermissionMismatch: no execute (x) on '/{container}/{d}'" + hint
    if action == "write" and (container, path.strip("/")) not in acls:      # creating a NEW file
        parent = "/".join(parts[:-1])
        if "w" not in acls.get((container, parent), {}).get(identity, ""):
            return f"403 AuthorizationPermissionMismatch: no 'w' on folder '/{container}/{parent}'" + hint
        return "ALLOW  via ACL (w+x on the folder)"
    need = "r" if action == "read" else "w"
    if need not in acls.get((container, path.strip("/")), {}).get(identity, ""):
        return f"403 AuthorizationPermissionMismatch: no '{need}' on the file" + hint
    return "ALLOW  via ACL"

def new_file(container, path, acls, defaults):
    """What ADLS does when a file is CREATED: the parent's DEFAULT ACL is copied to it as its access ACL.
    Existing files are never changed by later ACL edits on the folder."""
    parent = "/".join(path.strip("/").split("/")[:-1])
    acls[(container, path.strip("/"))] = {k: v.replace("x", "-") for k, v in defaults.get((container, parent), {}).items()}
    return acls[(container, path.strip("/"))]

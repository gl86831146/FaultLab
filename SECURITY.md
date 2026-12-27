# Security

FaultLab V1.0 is a single-user research prototype. Bind to loopback, or access a remote instance via an SSH tunnel. Do not expose a public anonymous port; X-Local is not authentication. Do not commit .env, papers, research archives or untrusted pickled/joblib models. If a key is leaked, revoke and replace it. Before public deployment implement authentication, TLS, access control, rate limits, upload/compute isolation and audit logging.

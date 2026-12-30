# Deployment hardening still required

The current application is a local demonstration. The frontend sends PDF bytes to the local API; it is not browser-only processing. Keep both services bound to loopback and use trusted files. A hosted deployment would send documents to a server and must not be exposed until its risks are addressed.

Before any hosted release, conduct and remediate a dependency audit; enforce request and upload size limits; isolate PDF processing and constrain CPU, memory and execution time; define and verify retention and deletion policies for uploads, logs and derived data; add authentication and appropriate access controls; and review secure deployment configuration, including TLS, secrets, network boundaries and monitoring. These are outstanding tasks, not implemented guarantees.

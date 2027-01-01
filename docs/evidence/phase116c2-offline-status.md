# Phase 11.6c-2: offline Debian tracker comparison

Public Debian security tracker JSON downloaded over normal TLS on 2027-01-01 and compared locally; SHA-256 `450dad5d89bcb40738c3db9edb4842fcc8dbaaed96475eabab49603a04f420bf`, 106,128,090 bytes. The transport was authenticated using the host trust store; the JSON has no independently verified signature or snapshot timestamp. Status and fixed version are tracker **release/source** fields, not an exact installed-version comparison or binary-code applicability. Urgency is Debian's field, not CVSS severity. `none reported` is not proof no fix exists. Source package mapping was checked against `dpkg-query` in the candidate. Exposure and severity remain unassessed. The base and scanner provenance gaps remain open.

| CVE | Installed binary and version | Source | Trixie release status | Tracker archive versions | Fixed source version | Debian urgency | no-DSA note |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CVE-2026-3184 | bsdutils 1:2.41.5-0+deb13u1 | util-linux | open | trixie: 2.41.5-0+deb13u1, trixie-security: 2.41.5-0+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-91094 | dpkg 1.22.22 | dpkg | open | trixie: 1.22.22 | none reported | not yet assigned | Minor issue |
| CVE-2026-102010 | gcc-14-base 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-114690 | gcc-14-base 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-114691 | gcc-14-base 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-115455 | gcc-14-base 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-115456 | gcc-14-base 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-125709 | gcc-14-base 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-95619 | gcc-14-base 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-54369 | libacl1 2.3.2-2+b1 | acl | open | trixie: 2.3.2-2 | none reported | not yet assigned | Will be fixed first in unstable, then point release update; not to be backported by individual patches |
| CVE-2026-54370 | libacl1 2.3.2-2+b1 | acl | open | trixie: 2.3.2-2 | none reported | not yet assigned | Will be fixed first in unstable, then point release update; not to be backported by individual patches |
| CVE-2026-54371 | libattr1 1:2.5.2-3 | attr | open | trixie: 1:2.5.2-3 | none reported | not yet assigned | Will be fixed first in unstable, then point release update; not to be backported by individual patches |
| CVE-2026-3184 | libblkid1 2.41.5-0+deb13u1 | util-linux | open | trixie: 2.41.5-0+deb13u1, trixie-security: 2.41.5-0+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-42250 | libbz2-1.0 1.0.8-6 | bzip2 | open | trixie: 1.0.8-6 | none reported | not yet assigned | Minor issue |
| CVE-2026-145112 | libc-bin 2.41-12+deb13u6 | glibc | open | trixie: 2.41-12+deb13u5, trixie-security: 2.41-12+deb13u6 | none reported | not yet assigned | Minor issue |
| CVE-2026-146837 | libc-bin 2.41-12+deb13u6 | glibc | open | trixie: 2.41-12+deb13u5, trixie-security: 2.41-12+deb13u6 | none reported | not yet assigned | Minor issue |
| CVE-2026-146838 | libc-bin 2.41-12+deb13u6 | glibc | open | trixie: 2.41-12+deb13u5, trixie-security: 2.41-12+deb13u6 | none reported | not yet assigned | Minor issue |
| CVE-2026-148716 | libc-bin 2.41-12+deb13u6 | glibc | open | trixie: 2.41-12+deb13u5, trixie-security: 2.41-12+deb13u6 | none reported | not yet assigned | Minor issue |
| CVE-2026-145112 | libc6 2.41-12+deb13u6 | glibc | open | trixie: 2.41-12+deb13u5, trixie-security: 2.41-12+deb13u6 | none reported | not yet assigned | Minor issue |
| CVE-2026-146837 | libc6 2.41-12+deb13u6 | glibc | open | trixie: 2.41-12+deb13u5, trixie-security: 2.41-12+deb13u6 | none reported | not yet assigned | Minor issue |
| CVE-2026-146838 | libc6 2.41-12+deb13u6 | glibc | open | trixie: 2.41-12+deb13u5, trixie-security: 2.41-12+deb13u6 | none reported | not yet assigned | Minor issue |
| CVE-2026-148716 | libc6 2.41-12+deb13u6 | glibc | open | trixie: 2.41-12+deb13u5, trixie-security: 2.41-12+deb13u6 | none reported | not yet assigned | Minor issue |
| CVE-2026-102010 | libgcc-s1 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-114690 | libgcc-s1 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-114691 | libgcc-s1 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-115455 | libgcc-s1 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-115456 | libgcc-s1 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-125709 | libgcc-s1 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-95619 | libgcc-s1 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-3184 | liblastlog2-2 2.41.5-0+deb13u1 | util-linux | open | trixie: 2.41.5-0+deb13u1, trixie-security: 2.41.5-0+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-3184 | libmount1 2.41.5-0+deb13u1 | util-linux | open | trixie: 2.41.5-0+deb13u1, trixie-security: 2.41.5-0+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2025-6141 | libncursesw6 6.5+20250216-2 | ncurses | open | trixie: 6.5+20250216-2 | none reported | not yet assigned | Minor issue |
| CVE-2025-69720 | libncursesw6 6.5+20250216-2 | ncurses | open | trixie: 6.5+20250216-2 | none reported | not yet assigned | Minor issue |
| CVE-2025-8941 | libpam-modules 1.7.0-5 | pam | undetermined | trixie: 1.7.0-5 | none reported | not yet assigned | — |
| CVE-2026-54411 | libpam-modules 1.7.0-5 | pam | open | trixie: 1.7.0-5 | none reported | not yet assigned | Minor issue |
| CVE-2025-8941 | libpam-modules-bin 1.7.0-5 | pam | undetermined | trixie: 1.7.0-5 | none reported | not yet assigned | — |
| CVE-2026-54411 | libpam-modules-bin 1.7.0-5 | pam | open | trixie: 1.7.0-5 | none reported | not yet assigned | Minor issue |
| CVE-2025-8941 | libpam-runtime 1.7.0-5 | pam | undetermined | trixie: 1.7.0-5 | none reported | not yet assigned | — |
| CVE-2026-54411 | libpam-runtime 1.7.0-5 | pam | open | trixie: 1.7.0-5 | none reported | not yet assigned | Minor issue |
| CVE-2025-8941 | libpam0g 1.7.0-5 | pam | undetermined | trixie: 1.7.0-5 | none reported | not yet assigned | — |
| CVE-2026-54411 | libpam0g 1.7.0-5 | pam | open | trixie: 1.7.0-5 | none reported | not yet assigned | Minor issue |
| CVE-2026-3184 | libsmartcols1 2.41.5-0+deb13u1 | util-linux | open | trixie: 2.41.5-0+deb13u1, trixie-security: 2.41.5-0+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-119371 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-119372 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-119373 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-119375 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-119376 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-119377 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-119378 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-119379 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-119586 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-119591 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-145576 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-145577 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-152923 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-154739 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-154740 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-154741 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-154742 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-156327 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-156328 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-156329 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-156330 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-156331 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-156332 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-156333 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-156334 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-156335 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159445 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159446 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159447 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159448 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159449 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159450 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159451 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159452 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159453 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159454 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159455 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159456 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159457 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159458 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159459 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159460 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159502 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159503 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-159504 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-161338 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-161339 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-162305 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-162306 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-162307 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-162312 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-162442 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | — |
| CVE-2026-162672 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | — |
| CVE-2026-50812 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-50813 | libsqlite3-0 3.46.1-7+deb13u2 | sqlite3 | open | trixie: 3.46.1-7+deb13u2 | none reported | not yet assigned | Minor issue |
| CVE-2026-107495 | libssl3t64 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-120664 | libssl3t64 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Minor issue, fix along with next DSA |
| CVE-2026-121481 | libssl3t64 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with future update |
| CVE-2026-133887 | libssl3t64 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-136763 | libssl3t64 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-72896 | libssl3t64 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-95690 | libssl3t64 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with future update |
| CVE-2026-102010 | libstdc++6 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-114690 | libstdc++6 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-114691 | libstdc++6 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-115455 | libstdc++6 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-115456 | libstdc++6 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-125709 | libstdc++6 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-95619 | libstdc++6 14.2.0-19 | gcc-14 | open | trixie: 14.2.0-19 | none reported | not yet assigned | Minor issue |
| CVE-2026-15059 | libsystemd0 257.13-1~deb13u1 | systemd | open | trixie: 257.13-1~deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-16742 | libsystemd0 257.13-1~deb13u1 | systemd | open | trixie: 257.13-1~deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2025-6141 | libtinfo6 6.5+20250216-2 | ncurses | open | trixie: 6.5+20250216-2 | none reported | not yet assigned | Minor issue |
| CVE-2025-69720 | libtinfo6 6.5+20250216-2 | ncurses | open | trixie: 6.5+20250216-2 | none reported | not yet assigned | Minor issue |
| CVE-2026-15059 | libudev1 257.13-1~deb13u1 | systemd | open | trixie: 257.13-1~deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-16742 | libudev1 257.13-1~deb13u1 | systemd | open | trixie: 257.13-1~deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-3184 | libuuid1 2.41.5-0+deb13u1 | util-linux | open | trixie: 2.41.5-0+deb13u1, trixie-security: 2.41.5-0+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-3184 | login 1:4.16.0-2+really2.41.5-0+deb13u1 | util-linux | open | trixie: 2.41.5-0+deb13u1, trixie-security: 2.41.5-0+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2024-56433 | login.defs 1:4.17.5-0+deb13u1 | shadow | open | trixie: 1:4.17.4-2, trixie-security: 1:4.17.5-0+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-3184 | mount 2.41.5-0+deb13u1 | util-linux | open | trixie: 2.41.5-0+deb13u1, trixie-security: 2.41.5-0+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2025-6141 | ncurses-base 6.5+20250216-2 | ncurses | open | trixie: 6.5+20250216-2 | none reported | not yet assigned | Minor issue |
| CVE-2025-69720 | ncurses-base 6.5+20250216-2 | ncurses | open | trixie: 6.5+20250216-2 | none reported | not yet assigned | Minor issue |
| CVE-2025-6141 | ncurses-bin 6.5+20250216-2 | ncurses | open | trixie: 6.5+20250216-2 | none reported | not yet assigned | Minor issue |
| CVE-2025-69720 | ncurses-bin 6.5+20250216-2 | ncurses | open | trixie: 6.5+20250216-2 | none reported | not yet assigned | Minor issue |
| CVE-2026-107495 | openssl 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-120664 | openssl 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Minor issue, fix along with next DSA |
| CVE-2026-121481 | openssl 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with future update |
| CVE-2026-133887 | openssl 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-136763 | openssl 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-72896 | openssl 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-95690 | openssl 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with future update |
| CVE-2026-107495 | openssl-provider-legacy 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-120664 | openssl-provider-legacy 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Minor issue, fix along with next DSA |
| CVE-2026-121481 | openssl-provider-legacy 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with future update |
| CVE-2026-133887 | openssl-provider-legacy 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-136763 | openssl-provider-legacy 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-72896 | openssl-provider-legacy 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with next DSA |
| CVE-2026-95690 | openssl-provider-legacy 3.5.10-1~deb13u1 | openssl | open | trixie: 3.5.9-1~deb13u1, trixie-security: 3.5.10-1~deb13u1 | none reported | not yet assigned | Fix along with future update |
| CVE-2024-56433 | passwd 1:4.17.5-0+deb13u1 | shadow | open | trixie: 1:4.17.4-2, trixie-security: 1:4.17.5-0+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-118860 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-118861 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-118862 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-118863 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-118864 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-139841 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-139842 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-139843 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-139845 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-140091 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-147836 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-147837 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-148636 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-151128 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-151129 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-15534 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | Wait for exposure unstable and coordinate with Perl maintainers |
| CVE-2026-160808 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-160809 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-160810 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-160812 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-160813 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-161207 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-162488 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-40558 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-82560 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | Minor issue |
| CVE-2026-93469 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | — |
| CVE-2026-9538 | perl-base 5.40.1-6+deb13u1 | perl | open | trixie: 5.40.1-6+deb13u1 | none reported | not yet assigned | Minor issue; wait for regressions upstream sorted out |
| CVE-2026-18477 | tar 1.35+dfsg-3.1 | tar | open | trixie: 1.35+dfsg-3.1 | none reported | not yet assigned | Minor issue |
| CVE-2026-18508 | tar 1.35+dfsg-3.1 | tar | open | trixie: 1.35+dfsg-3.1 | none reported | not yet assigned | Minor issue |
| CVE-2026-5704 | tar 1.35+dfsg-3.1 | tar | open | trixie: 1.35+dfsg-3.1 | none reported | not yet assigned | Minor issue |
| CVE-2026-3184 | util-linux 2.41.5-0+deb13u1 | util-linux | open | trixie: 2.41.5-0+deb13u1, trixie-security: 2.41.5-0+deb13u1 | none reported | not yet assigned | Minor issue |

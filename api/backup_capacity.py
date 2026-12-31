"""Report whether the configured storage budget has a supported encrypted backup."""
import sys

from api import backup, documents, encrypted_backup


def report():
    _, _, count, pdf_bytes = documents.quota_configuration()
    # The snapshot permits a database up to MAX_DB independently of PDF quota.
    # Even before ZIP headers and the manifest, this is a conservative lower
    # bound on the package capacity needed to cover the permitted maxima.
    minimum = pdf_bytes + backup.MAX_DB + backup.MAX_MANIFEST
    return {
        'global_document_count': count,
        'global_pdf_bytes': pdf_bytes,
        'snapshot_database_limit_bytes': backup.MAX_DB,
        'snapshot_manifest_limit_bytes': backup.MAX_MANIFEST,
        'minimum_required_bytes_before_archive_overhead': minimum,
        'fernet_plaintext_limit_bytes': encrypted_backup.MAX_PLAINTEXT,
        'supported': False,
    }


def main():
    try:
        result = report()
    except ValueError as exc:
        print(f'Backup capacity: UNSUPPORTED (invalid quota configuration: {exc})', file=sys.stderr)
        return 1
    for name, value in result.items():
        if name != 'supported':
            print(f'{name}: {value}')
    # There is no configuration for which the current database bound fits.
    # If limits change, require an explicit review of ZIP overhead and the
    # independently unbounded live database before ever claiming readiness.
    print('Backup capacity: UNSUPPORTED; production readiness BLOCKED')
    print('Fernet cannot cover the snapshot bounds; archive overhead is additional. '
          'The live database is not bounded by the PDF quota.')
    return 1


if __name__ == '__main__':
    sys.exit(main())

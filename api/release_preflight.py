"""Fail-closed diagnostics for a hosted release; this does not enable hosting."""
import os
import sys

from api import backup_capacity, documents, pdf_backend
from api.pdf_process import PDFError

# Paths identify evidence for a future review; presence is not verification.
EVIDENCE = {
    'target_host_isolation': 'RTL_EVIDENCE_HOST_ISOLATION',
    'vulnerability_remediation': 'RTL_EVIDENCE_VULNERABILITIES',
    'artifact_provenance': 'RTL_EVIDENCE_PROVENANCE',
    'encrypted_backup_capacity': 'RTL_EVIDENCE_BACKUP_CAPACITY',
}


def hosted_requested():
    return os.environ.get('RTL_HOSTED_MODE', '').lower() not in ('', '0', 'false')


def report():
    gates = {}
    try:
        mode, _, _ = pdf_backend.configuration()
        gates['pdf_backend_configuration'] = 'unsupported local backend' if mode == 'local' else 'unverified broker'
    except PDFError:
        gates['pdf_backend_configuration'] = 'invalid'
    try:
        documents.quota_configuration()
        gates['storage_quota_configuration'] = 'valid'
    except ValueError:
        gates['storage_quota_configuration'] = 'invalid'
    try:
        capacity = backup_capacity.report()
        # A future capacity implementation requires its own independent review.
        gates['encrypted_backup_capacity'] = 'unverified' if capacity.get('supported') is True else 'unsupported'
    except (ValueError, KeyError, TypeError):
        gates['encrypted_backup_capacity'] = 'invalid or unknown'
    gates['https_cookie_origin_and_proxy'] = 'unsupported local-only configuration'
    gates['hosted_application_controls'] = 'unsupported'
    for gate, variable in EVIDENCE.items():
        value = os.environ.get(variable, '')
        gates['evidence_' + gate] = 'unverified' if value else 'missing'
    return gates


def main():
    for name, result in report().items():
        print(f'{name}: {result}')
    print('Hosted release: BLOCKED; evidence is not validated and hosted mode is disabled')
    return 1


if __name__ == '__main__':
    sys.exit(main())

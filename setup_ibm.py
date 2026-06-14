"""Enregistre la clé API IBM Quantum sur cette machine (une seule fois).

1. Crée un compte gratuit sur https://quantum.cloud.ibm.com/
2. Copie ta clé API depuis le tableau de bord
3. Lance :  python setup_ibm.py TA_CLE_API

La clé est stockée par Qiskit dans ~/.qiskit/qiskit-ibm.json ; ensuite les
expériences acceptent --target ibm.
"""

import sys

from qiskit_ibm_runtime import QiskitRuntimeService


def main() -> None:
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    token = sys.argv[1].strip()
    QiskitRuntimeService.save_account(
        channel="ibm_quantum_platform", token=token, overwrite=True
    )
    service = QiskitRuntimeService()
    backends = service.backends(operational=True, simulator=False)
    print("Compte enregistré. QPU accessibles :")
    for b in backends:
        print(f"  - {b.name} ({b.num_qubits} qubits)")


if __name__ == "__main__":
    main()

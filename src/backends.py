"""Sélection du backend : simulateur idéal, faux backend bruité, ou vrai QPU IBM.

Les trois cibles s'utilisent de la même façon grâce au mode de test local
de qiskit-ibm-runtime : SamplerV2(mode=backend) fonctionne partout.
"""

from qiskit_aer import AerSimulator
from qiskit_ibm_runtime.fake_provider import FakeSherbrooke


def get_backend(target: str = "fake", name: str | None = None):
    """Retourne un backend selon la cible.

    - "ideal" : simulateur parfait (Aer), aucun bruit
    - "fake"  : réplique locale d'ibm_sherbrooke (127 qubits Eagle) avec
                son vrai modèle de bruit mesuré — gratuit et illimité
    - "ibm"   : vrai QPU IBM (consomme les minutes du plan gratuit).
                `name` fige la machine (ex: "ibm_marrakesh") — indispensable
                pour comparer des runs entre eux ; sinon least_busy, qui
                peut changer de machine d'un run à l'autre.
    """
    if target == "ideal":
        return AerSimulator()
    if target == "fake":
        return FakeSherbrooke()
    if target == "ibm":
        from qiskit_ibm_runtime import QiskitRuntimeService

        service = QiskitRuntimeService()
        if name:
            backend = service.backend(name)
        else:
            backend = service.least_busy(operational=True, simulator=False)
        print(f"QPU sélectionné : {backend.name} ({backend.num_qubits} qubits)")
        return backend
    raise ValueError(f"Cible inconnue : {target!r} (attendu : ideal, fake, ibm)")

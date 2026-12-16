from pathlib import Path

from analysis.observed import ecb_report, payment_report, public_report
from workbench.server import make_dataset, run

ROOT = Path(__file__).parent
SOURCE = "https://data.ecb.europa.eu/data/datasets/PAY"


def seed():
    path = ROOT / "data" / "ecb-credit-transfers.csv"
    raw = path.read_text(encoding="utf-8")
    return make_dataset("ECB quarterly credit transfers", SOURCE, "ECB payments CSV",
                        path.name, ecb_report(raw), raw)


if __name__ == "__main__":
    run(ROOT / "docs", 3101, ROOT / "work" / "workspace.json", seed,
        "Banking Payments", {"ECB payments CSV": ecb_report, "Payment event CSV": payment_report},
        public_report)

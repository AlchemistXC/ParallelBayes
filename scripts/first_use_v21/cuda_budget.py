"""Sensitivity analysis for the reported CPU-only stop. No imputed receipts."""

import json

from phase1 import estimate as e

# Rounded Windows report prices. Use the reported subtotal for the paid ledger.
CPU = {
    ("rwm", "sequential"): 9.58,
    ("rwm", "w32"): 31.78,
    ("rwm", "w64"): 51.61,
    ("mala", "sequential"): 27.03,
    ("mala", "w32"): 1120.41,
    ("mala", "w64"): 1311.39,
}
PAID = 410.63 + 32.59 + 2551.79 + 1.90


def sensitivity():
    data = e.sources()

    def price(key, stress):
        model, device, kernel, arm = key
        proxy = (64, 65536) if model == "g64" else e.old.LOGISTIC
        return e.price(*data[:2], proxy, 1024, device, kernel, arm, stress)

    observed = {("g64", "cpu", *k): v for k, v in CPU.items()}
    ratios = {k: v / price(k, False) for k, v in observed.items()}
    missing = [k for k in e.MATCH if k not in observed]
    assert len(missing) == 18
    output = {
        "measured": 6,
        "unmeasured": 18,
        "known_worker_seconds": PAID,
        "capacity_hours": 158,
        "automatic_release": False,
    }
    for stress in (False, True):
        remaining = sum(price(k, stress) for k in missing) / 3600
        scenario = {"remaining_qualification_minutes": 60 * remaining}
        for mode in ("no_transfer", "direct_arms_only", "planned_transfer"):
            factors = {}
            if mode != "no_transfer":
                for kernel in e.old.KERNELS:
                    for arm in (*e.old.ALL_ARMS, "probe_only"):
                        if mode == "direct_arms_only" and arm not in ("sequential", "w32", "w64"):
                            continue
                        basis = arm if arm in ("sequential", "w64") else "w32"
                        prior = (
                            1
                            if not stress or arm == "sequential"
                            else 3
                            if arm in ("w32", "w64")
                            else 1.5
                        )
                        factors["g64", "cpu", kernel, arm] = max(
                            1.0, ratios["g64", "cpu", kernel, basis] / prior
                        )
            rows = e.ledger(data, stress, factors)
            modules = {
                k: max(h, output.get("base", {}).get(mode, {}).get("modules", {}).get(k, 0))
                for k, (_, h) in rows.items()
                if not k.startswith("首阶段")
            }
            later = sum(modules.values())
            total = PAID / 3600 + remaining + later
            scenario[mode] = {
                "later_hours": later,
                "remaining_hours": later + remaining,
                "total_hours": total,
                "required_capacity_hours": total / 0.8,
                "modules": modules,
            }
        output["stress" if stress else "base"] = scenario
    return output


if __name__ == "__main__":
    print(json.dumps(sensitivity(), indent=2, ensure_ascii=False, allow_nan=False))

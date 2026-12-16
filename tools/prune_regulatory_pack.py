"""Cut the regulatory evidence pack down to what the homepage animation reads.

The molecular animation's transcription scene (``static/molecular/regulation.js``)
was built against ``reg-pack.json``, a 2 MB table of differential-expression
results from a single-cell cohort analysis (about 4,000 rows across four
regulatory families). On the homepage the scene is fixed to one family
(TEAD, YAP/TAZ), one transcription factor (TEAD1), one target gene (CFL1) and
five named proteins, and it runs with the evidence overlay switched off, so it
only checks whether a record *exists* for a gene; it never shows a value.

Publishing the full table would put unrelated, possibly unpublished, cohort
statistics on a public website for no visual gain. This script keeps only the
records the scene looks up and replaces every statistic with ``null``, so the
public file shows which genes have evidence but not what the evidence is.

Usage::

    python tools/prune_regulatory_pack.py path/to/reg-pack.json path/to/reg-meta.json

It writes ``static/molecular/models/reg-pack.json`` and copies ``reg-meta.json``
alongside it, and prints how much was removed.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_DIR / "static" / "molecular" / "models"

# The homepage scene, as configured in static/molecular/regulation.js.
FAMILY = "tead"
FACTOR = "TEAD1"
TARGET = "CFL1"

# Modalities the scene looks up per gene, and per network edge.
GENE_MODALITIES = ("rna", "grn_tf")
EDGE_MODALITY = "grn"

# Columns holding measured values. Identifiers and method labels are kept,
# because the scene uses the replicate unit to pick records.
STATISTIC_COLUMNS = (
    "log2fc",
    "pval",
    "fdr",
    "n_case",
    "n_control",
    "case_mean",
    "control_mean",
)


def kept_edges(pack: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the network edges the scene uses: FACTOR regulating TARGET.

    Parameters
    ----------
    pack : dict[str, Any]
        The full evidence pack.

    Returns
    -------
    list[dict[str, Any]]
        Matching edges from the family's network.

    Raises
    ------
    ValueError
        If no edge links FACTOR to TARGET, since the scene would then fail.
    """
    edges = [
        edge
        for edge in pack["networks"][FAMILY]
        if FACTOR in edge["regulators"] and edge["target"] == TARGET
    ]
    if not edges:
        raise ValueError(f"No {FAMILY} network edge from {FACTOR} to {TARGET}.")
    return edges


def kept_keys(meta: dict[str, Any], edges: list[dict[str, Any]]) -> dict[str, set[str]]:
    """List the record keys the scene may look up, by modality.

    Parameters
    ----------
    meta : dict[str, Any]
        The pack's metadata, holding each family's member genes.
    edges : list[dict[str, Any]]
        Network edges kept by :func:`kept_edges`.

    Returns
    -------
    dict[str, set[str]]
        Gene symbols for the per-gene modalities and edge features for the
        network modality.
    """
    family = meta["families"][FAMILY]
    genes = {*family["factors"], *family["core"], *family["cofactors"], TARGET}
    keys = {modality: set(genes) for modality in GENE_MODALITIES}
    keys[EDGE_MODALITY] = {edge["feature"] for edge in edges if edge.get("feature")}
    return keys


def prune(meta: dict[str, Any], pack: dict[str, Any]) -> dict[str, Any]:
    """Build the reduced pack, with statistics replaced by ``null``.

    Row indices in the ``preferred`` and ``alternatives`` indexes are
    renumbered to point into the reduced row list.

    Parameters
    ----------
    meta : dict[str, Any]
        The pack's metadata (column schema and family definitions).
    pack : dict[str, Any]
        The full evidence pack.

    Returns
    -------
    dict[str, Any]
        A pack with the same structure, holding only the kept records.
    """
    edges = kept_edges(pack)
    keys = kept_keys(meta, edges)
    statistic_indices = [meta["schema"].index(column) for column in STATISTIC_COLUMNS]

    old_to_new: dict[int, int] = {}
    rows: list[list[Any]] = []

    def remap(old_indices: list[int]) -> list[int]:
        for old_index in old_indices:
            if old_index not in old_to_new:
                row = list(pack["rows"][old_index])
                for column in statistic_indices:
                    row[column] = None
                old_to_new[old_index] = len(rows)
                rows.append(row)
        return [old_to_new[old_index] for old_index in old_indices]

    indexes: dict[str, dict[str, dict[str, list[int]]]] = {"preferred": {}, "alternatives": {}}
    for index_name, index in indexes.items():
        for modality, wanted in keys.items():
            source = pack[index_name].get(modality, {})
            index[modality] = {key: remap(source[key]) for key in sorted(wanted) if key in source}

    networks: dict[str, list[dict[str, Any]]] = {family: [] for family in pack["networks"]}
    networks[FAMILY] = edges

    # "functions" annotates genes for other views of the original viewer and
    # is not read by the homepage scene.
    unused = {"rows", "preferred", "alternatives", "networks", "functions"}
    reduced = {key: value for key, value in pack.items() if key not in unused}
    reduced.update(rows=rows, networks=networks, **indexes)
    return reduced


def main() -> None:
    """Read the full pack, write the reduced one and report what changed."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pack_path", type=Path, help="Full reg-pack.json")
    parser.add_argument("meta_path", type=Path, help="Matching reg-meta.json")
    arguments = parser.parse_args()

    meta = json.loads(arguments.meta_path.read_text(encoding="utf-8"))
    pack = json.loads(arguments.pack_path.read_text(encoding="utf-8"))
    reduced = prune(meta, pack)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / "reg-pack.json"
    output_path.write_text(json.dumps(reduced, separators=(",", ":")), encoding="utf-8")
    shutil.copyfile(arguments.meta_path, OUTPUT_DIR / "reg-meta.json")

    kept_edges_total = sum(len(edges) for edges in reduced["networks"].values())
    original_edges_total = sum(len(edges) for edges in pack["networks"].values())
    print(f"Rows: kept {len(reduced['rows'])} of {len(pack['rows'])}, statistics set to null")
    print(f"Network edges: kept {kept_edges_total} of {original_edges_total}")
    print(f"Wrote {output_path.relative_to(PROJECT_DIR)} ({output_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

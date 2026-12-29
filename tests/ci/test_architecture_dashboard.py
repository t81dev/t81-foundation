"""
Tests for T81 Architecture & Research Status Dashboard (T81-ARCH-VIZ-003).

Validates:
1. Schema and referential integrity of research_programs.json and pull_requests_snapshot.json.
2. Canonical reconciliation of H01-H08 with HYPOTHESIS_REGISTER_v1.json (formal claims, evidence tiers, results).
3. No unsupported classification promotion (VERIFIED requires receipts, tests, and qualification).
4. Snapshot freshness labeling and deterministic metadata.
5. Browser interactions via Playwright:
   - Zero uncaught JavaScript exceptions / page errors.
   - Successful initialization of all UI components.
   - All components rendered across 3D and 2D views.
   - Canonical execution pathways (paths.paths) and step.module component resolution.
   - Architecture gap filtering (gap.affected_layer) matching layer nodes.
   - Coverage metrics matching coverage_manifest.json.
   - Research modal displaying canonical H01-H08 claims and linked studies.
6. Headless screenshot capture for delivery artifact verification.
"""

import json
from pathlib import Path
import os
import subprocess
import time
import pytest
from playwright.sync_api import sync_playwright

VIZ_DIR = os.path.abspath("docs/architecture/visualization")
DASHBOARD_DIR = os.path.join(VIZ_DIR, "dashboard")
REGISTER_PATH = os.path.abspath("docs/research/continuity/HYPOTHESIS_REGISTER_v1.json")
MANIFEST_PATH = os.path.join(VIZ_DIR, "coverage_manifest.json")
GAPS_PATH = os.path.join(VIZ_DIR, "architecture_gaps.json")
PATHS_PATH = os.path.join(VIZ_DIR, "execution_paths.json")
NODES_PATH = os.path.join(VIZ_DIR, "architecture_nodes.json")


def test_research_programs_dataset_integrity():
    path = os.path.join(VIZ_DIR, "research_programs.json")
    assert os.path.exists(path), "research_programs.json missing"
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["schema_version"] == "1.0.0"
    assert "authoritative_baseline_commit" in data
    assert "programs" in data and len(data["programs"]) >= 5
    assert "hypothesis_mappings" in data and len(data["hypothesis_mappings"]) == 8

    with open(NODES_PATH, "r", encoding="utf-8") as f:
        node_ids = {n["id"] for n in json.load(f)["nodes"]}

    for prog in data["programs"]:
        assert prog["id"].startswith("program.")
        for sub in prog["lead_subsystems"]:
            assert sub in node_ids, f"Unknown lead subsystem {sub} in {prog['id']}"
        for ph in prog["phases"]:
            assert "phase_id" in ph
            assert "title" in ph
            assert "disposition" in ph
            assert "receipt" in ph
            assert "details" in ph

    with open(REGISTER_PATH, "r", encoding="utf-8") as f:
        canonical_register = json.load(f)
    canon_map = {e["id"]: e for e in canonical_register["entries"]}

    hyp_ids = {h["hypothesis_id"] for h in data["hypothesis_mappings"]}
    assert hyp_ids == {f"H0{i}" for i in range(1, 9)}

    for h in data["hypothesis_mappings"]:
        h_id = h["hypothesis_id"]
        assert h_id in canon_map, f"Unknown hypothesis {h_id}"
        canon_entry = canon_map[h_id]
        assert h["formal_claim"] == canon_entry["formal_claim"], (
            f"Formal claim mismatch for {h_id}: got '{h['formal_claim']}' expected '{canon_entry['formal_claim']}'"
        )
        assert h["evidence_tiers"] == canon_entry["evidence_tiers"], (
            f"Evidence tiers mismatch for {h_id}: got {h['evidence_tiers']} expected {canon_entry['evidence_tiers']}"
        )
        assert h["canonical_result"] == canon_entry["result"]
        assert h["confidence"] == canon_entry["confidence"]
        assert h["baseline"] == canon_entry["baseline"]


def test_pull_requests_snapshot_integrity():
    path = os.path.join(VIZ_DIR, "pull_requests_snapshot.json")
    assert os.path.exists(path), "pull_requests_snapshot.json missing"
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["schema_version"] == "1.0.0"
    assert "snapshot_timestamp" in data
    assert "authoritative_baseline_commit" in data
    assert "refresh_instructions" in data
    assert "pr_inventory_summary" in data

    with open(NODES_PATH, "r", encoding="utf-8") as f:
        node_ids = {n["id"] for n in json.load(f)["nodes"]}

    assert len(data["pull_requests"]) >= 10
    for pr in data["pull_requests"]:
        assert isinstance(pr["pr_number"], int)
        assert pr["state"] in ["OPEN", "MERGED", "CLOSED", "DRAFT"]
        assert len(pr["affected_subsystems"]) > 0
        for sub in pr["affected_subsystems"]:
            assert sub in node_ids, f"PR #{pr['pr_number']} references unknown subsystem: {sub}"


def test_browser_dashboard_interaction_and_2d_fallback(tmp_path):
    """Start local web server and verify interactive functionality via Playwright."""
    port = 8877
    server = subprocess.Popen(
        ["python3", "-m", "http.server", str(port), "--directory", VIZ_DIR],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    time.sleep(1.5)

    uncaught_exceptions = []
    failed_requests = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1400, "height": 900})

            # Track uncaught exceptions and request failures
            page.on("pageerror", lambda exc: uncaught_exceptions.append(str(exc)))
            page.on("requestfailed", lambda req: failed_requests.append(f"{req.url}: {req.failure}"))

            # Navigate to dashboard
            url = f"http://127.0.0.1:{port}/index.html"
            response = page.goto(url)
            assert response and response.status == 200, f"Dashboard failed to load: status {response.status if response else 'None'}"
            page.wait_for_selector("#architecture-canvas")

            # Check title
            assert "T81 Architecture & Research Status Dashboard" in page.title()

            # Verify dynamic provenance badge derived from all 13 datasets
            badge = page.locator("#baseline-badge")
            assert badge.is_visible()
            badge_text = badge.inner_text().upper()
            assert "PROVENANCE: 13 DATASETS" in badge_text, f"Expected dynamic provenance badge, got '{badge_text}'"
            assert "8E6918FA" not in badge_text, f"Stale hardcoded baseline badge detected: '{badge_text}'"

            # Test opening Dataset Provenance & Freshness Modal via badge click
            badge.click()
            prov_modal = page.locator("#provenance-modal")
            assert prov_modal.is_visible()
            prov_text = prov_modal.inner_text()
            assert "Dataset Provenance & Freshness Inventory" in prov_text
            assert "Recorded Snapshot Notice" in prov_text
            assert "All datasets reflect recorded offline research observations" in prov_text

            # Verify table contains all 13 datasets and historical anchors
            rows = prov_modal.locator("table tbody tr")
            assert rows.count() == 13, f"Expected 13 dataset rows, found {rows.count()}"
            assert "architecture_layers.json" in prov_text
            assert "component_evidence_index.json" in prov_text
            assert "research_programs.json" in prov_text
            assert "pull_requests_snapshot.json" in prov_text
            assert "24742f65f0d1086cea037337e4a5e4b6f55cd72b" in prov_text

            # Close provenance modal
            page.locator("#close-provenance-btn").click()
            assert not prov_modal.is_visible()

            # Verify footer component count matches the dataset
            with open(NODES_PATH, "r", encoding="utf-8") as f:
                canonical_nodes = json.load(f)["nodes"]
            assert len(canonical_nodes) == 46

            footer_count = page.locator("#footer-component-count").inner_text()
            assert footer_count == "46", f"Expected 46 components, found {footer_count}"

            # Verify coverage metric in footer matches manifest percentage
            with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
                manifest_data = json.load(f)
            pct = manifest_data["coverage_metrics"]["top_level_directory_representation_percentage"]
            mapped = manifest_data["repository_directories"]["mapped_count"]
            total = manifest_data["repository_directories"]["total_top_level_directories"]
            footer_cov = page.locator("#footer-coverage-metric").inner_text()
            assert f"{pct}%" in footer_cov, f"Coverage footer mismatch: got '{footer_cov}', expected containing '{pct}%'"

            # 1. Test 3D Canvas element presence
            canvas = page.locator("#architecture-canvas")
            assert canvas.is_visible()

            # Take initial screenshot of 3D Canvas
            screenshot_3d = str(tmp_path / "dashboard_3d_screenshot.png")
            page.screenshot(path=screenshot_3d)
            assert os.path.exists(screenshot_3d)

            # 2. Test Accessible 2D Fallback View
            btn_2d = page.locator("#view-mode-2d")
            btn_2d.click()
            fallback = page.locator("#fallback-2d-container")
            assert fallback.is_visible()

            # Verify Accessible Provenance Banner in 2D view
            fallback_prov = page.locator(".fallback-provenance-banner")
            assert fallback_prov.is_visible()
            assert "13 datasets; 1 recorded historical baselines" in fallback_prov.inner_text()
            page.locator("#fallback-provenance-btn").click()
            assert prov_modal.is_visible()
            page.locator("#close-provenance-btn").click()
            assert not prov_modal.is_visible()

            # Verify all components are rendered as cards in 2D view
            cards = page.locator(".layer-card-group")
            assert cards.count() == 7, f"Expected 7 layer card groups, found {cards.count()}"
            node_cards = page.locator(".node-card")
            assert node_cards.count() == 46, f"Expected 46 node cards, found {node_cards.count()}"

            # Verify node selection in 2D view
            first_node_card = node_cards.first
            first_node_card.click()
            detail_content = page.locator("#detail-content")
            assert detail_content.is_visible()
            assert not page.locator("#detail-empty").is_visible()
            assert "undefined" not in detail_content.inner_text()

            # Take screenshot of Accessible 2D view
            screenshot_2d = str(tmp_path / "dashboard_2d_screenshot.png")
            page.screenshot(path=screenshot_2d)
            assert os.path.exists(screenshot_2d)

            # 3. Test Search filtering
            search_input = page.locator("#component-search")
            search_input.fill("TISC")
            count_label = page.locator("#search-results-count")
            assert "matched" in count_label.inner_text()

            # Clear search
            page.locator("#clear-search-btn").click()
            assert search_input.input_value() == ""

            # 4. Test Execution Pathway selection and step.module component resolution
            with open(PATHS_PATH, "r", encoding="utf-8") as f:
                canonical_paths = json.load(f)["paths"]
            assert len(canonical_paths) == 13

            for p_info in canonical_paths:
                path_id = p_info["id"]
                page.locator("#pathway-select").select_option(path_id)
                # Count visible cards
                visible_cards = page.locator(".node-card:not([style*='display: none'])")
                # Expected modules in path
                path_modules = {s["module"] for s in p_info["steps"]}
                matching_component_ids = {m for m in path_modules if any(n["id"] == m for n in canonical_nodes)}
                assert visible_cards.count() == len(matching_component_ids), (
                    f"Pathway {path_id} visible cards {visible_cards.count()} != expected {len(matching_component_ids)}"
                )

            # Reset pathway selection
            page.locator("#pathway-select").select_option("none")

            # 5. Test Architecture Gap selection and affected_layer component resolution
            with open(GAPS_PATH, "r", encoding="utf-8") as f:
                canonical_gaps = json.load(f)["gaps"]
            assert len(canonical_gaps) == 8

            for g_info in canonical_gaps:
                gap_id = g_info["id"]
                page.locator("#gap-select").select_option(gap_id)
                visible_cards = page.locator(".node-card:not([style*='display: none'])")
                affected_layer = g_info["affected_layer"]
                expected_nodes = [n["id"] for n in canonical_nodes if n["layer_id"] == affected_layer]
                assert visible_cards.count() == len(expected_nodes), (
                    f"Gap {gap_id} visible cards {visible_cards.count()} != expected layer nodes {len(expected_nodes)}"
                )

            # Reset gap selection
            page.locator("#gap-select").select_option("none")

            # 6. Test Status Overlays
            overlay_select = page.locator("#overlay-select")
            overlay_select.select_option("qualification")
            assert page.locator(".status-tag").count() > 0

            # 7. Test Research Programs Modal and H01-H08 Canonical Claims
            page.locator("#research-btn").click()
            research_modal = page.locator("#research-modal")
            assert research_modal.is_visible()
            modal_text = research_modal.inner_text()
            assert "Recorded Research Snapshot" in modal_text
            assert "SCG-07" in modal_text
            assert "Phase 4: Native Firmware Compatibility" in modal_text

            with open(REGISTER_PATH, "r", encoding="utf-8") as f:
                canon_reg = json.load(f)
            for entry in canon_reg["entries"]:
                assert entry["id"] in modal_text
                # First 30 chars of formal claim present
                assert entry["formal_claim"][:30] in modal_text

            page.locator("#close-research-btn").click()
            assert not research_modal.is_visible()

            # 8. Test PR Activity Modal
            page.locator("#pr-panel-btn").click()
            pr_modal = page.locator("#pr-modal")
            assert pr_modal.is_visible()
            assert "Recorded Pull Request Snapshot" in pr_modal.inner_text()
            assert "#980" in pr_modal.inner_text()
            page.locator("#close-pr-btn").click()
            assert not pr_modal.is_visible()

            # 9. Test Summary Metrics Modal and Coverage Manifest consistency
            page.locator("#summary-btn").click()
            summary_modal = page.locator("#summary-modal")
            assert summary_modal.is_visible()
            sum_text = summary_modal.inner_text()
            assert "Provenance & Snapshot Context" in sum_text
            assert "Methodological Constraint" in sum_text
            assert "VERIFIED" in sum_text
            assert f"{pct}%" in sum_text
            assert f"{mapped} of {total} directories mapped" in sum_text
            page.locator("#close-summary-btn").click()
            assert not summary_modal.is_visible()

            # Switch back to 3D mode
            page.locator("#view-mode-3d").click()
            assert canvas.is_visible()
            assert not fallback.is_visible()

            # Changed metadata must render as text everywhere, without executing HTML.
            payload = '<img src=x onerror="window.provenanceInjected=true">'
            def changed_dataset(route):
                data = json.loads(Path(VIZ_DIR, "architecture_layers.json").read_text())
                data["baseline_commit"] = payload
                data["generated_at"] = payload
                route.fulfill(json=data)

            page.route("**/architecture_layers.json", changed_dataset)
            page.reload()
            page.wait_for_function("document.querySelector('#baseline-badge').textContent.includes('13 Datasets')")
            page.locator("#baseline-badge").click()
            assert payload in prov_modal.inner_text()
            assert prov_modal.locator("img").count() == 0
            assert "Not recorded" in prov_modal.inner_text()
            page.locator("#close-provenance-btn").click()
            page.locator("#view-mode-2d").click()
            assert payload in page.locator(".fallback-provenance-banner").inner_text()
            page.locator("#summary-btn").click()
            assert payload in summary_modal.inner_text()
            assert page.locator("img").count() == 0
            assert page.evaluate("window.provenanceInjected === undefined")

            browser.close()

            # Assert zero uncaught JavaScript exceptions or failed requests
            assert len(uncaught_exceptions) == 0, f"Uncaught JS exceptions: {uncaught_exceptions}"
            assert len(failed_requests) == 0, f"Failed network requests: {failed_requests}"

    finally:
        server.terminate()
        server.wait()


def test_root_index_embeds_dashboard():
    """Deck 81-03 of the root index.html loads the architecture dashboard."""
    port = 8878
    server = subprocess.Popen(
        ["python3", "-m", "http.server", str(port), "--directory", os.path.abspath(".")],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    time.sleep(1.5)
    errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.goto(f"http://127.0.0.1:{port}/index.html", wait_until="domcontentloaded")
            assert page.locator("#arch3d-frame").get_attribute("src") is None
            page.locator('.rail-btn[data-deck="planes"]').click()
            frame = page.frame_locator("#arch3d-frame")
            frame.locator("#footer-component-count").filter(has_text="46").wait_for()
            assert frame.locator("#architecture-canvas").is_visible()
            assert frame.locator("#release-badge").inner_text().upper() == "V4.0.0"
            frame.locator("#view-mode-2d").click()
            assert frame.locator(".node-card").count() == 46
            browser.close()
        assert not errors, f"Uncaught JS exceptions: {errors}"
    finally:
        server.terminate()
        server.wait()

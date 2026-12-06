"""Wild Shape Beast List checks, run by tools/smoke_test.py (STYLE.md 7) in a fresh browser context."""
import json

CR_OK_LVL2 = {"CR 0", "CR 1/8", "CR 1/4"}


def run(page, base, check):
    def load(q):
        page.goto(base + q, wait_until="load")
        page.wait_for_selector("#list .card", timeout=15000)
        page.wait_for_timeout(300)


    # Druid 2, standard: only CR 1/4 or lower and no flying forms; 2014 also bars swimming (2024 doesn't)
    for ed in ("2014", "2024"):
        load(f"?ed={ed}&circle=standard&lvl=2")
        crs = page.eval_on_selector_all("#list .card:not(.locked) .cr", "els => els.map(e => e.textContent.trim())")
        check(len(crs) > 0, f"{ed} druid 2 shows beasts")
        check(all(c in CR_OK_LVL2 for c in crs), f"{ed} druid 2 shows only CR 1/4 or lower (got {sorted(set(crs) - CR_OK_LVL2)})")
        bad = page.evaluate("""ed => fetch('data/beasts.json').then(r => r.json()).then(d => {
            const ids = [...document.querySelectorAll('#list .card:not(.locked)[data-id]')].map(c => c.dataset.id);
            return d.beasts.filter(e => ids.includes(e.id)).filter(e => { const s = e.editions[ed].speed || {}; return s.fly || (ed === '2014' && s.swim); }).map(e => e.name);
        })""", ed)
        check(not bad, f"{ed} druid 2 shows no {'fly/swim' if ed == '2014' else 'fly'} forms (got {bad})")

    # Circle of the Moon 2024, level 6: max CR 2, and CR 2 beasts are listed
    load("?ed=2024&circle=moon&lvl=6")
    maxcr = page.locator("#rules .stat", has_text="Max CR").locator("b").inner_text()
    check(maxcr == "2", f"Moon 2024 level 6 shows max CR 2 (got {maxcr})")
    check(page.locator("#list .card:not(.locked) .cr", has_text="CR 2").count() > 0, "Moon 2024 level 6 lists CR 2 beasts")

    # beasts-by-CR chart renders with a bar per CR up to the maximum (0, 1/8, 1/4, 1/2, 1, 2)
    check(page.locator("#crChart svg").count() == 1, "CR chart renders")
    check(page.locator("#crChart .plot-bar").count() == 6, f"CR chart has 6 bars (got {page.locator('#crChart .plot-bar').count()})")

    # 2024 Cat is Tiny (Open5e lists it as Small; the build fixes it from 5e-bits)
    load("?ed=2024&circle=standard&lvl=2&q=cat")
    page.locator("#list .card-open", has_text="Cat").first.click()
    page.wait_for_selector("#detail[open] .sb-sub")
    check(page.inner_text("#detail .sb-sub").startswith("Tiny"), "2024 Cat stat block says Tiny")
    check(page.locator("#detail .dsb .dsb-abil > div").count() == 6, "stat block drawn by the shared statblock.js")
    page.keyboard.press("Escape")

    # deep link from the hub search opens the stat block; Moon druids see the Circle Forms AC note
    page.goto(base + "?ed=2024&circle=moon&lvl=6#beast=brown-bear", wait_until="load")
    page.wait_for_selector("#detail[open] .dsb", timeout=15000)
    check(page.inner_text("#dTitle") == "Brown Bear", "#beast=brown-bear opens the Brown Bear stat block")
    check("with Circle Forms" in page.inner_text("#detail .dsb"), "Moon stat block shows the Circle Forms AC")
    # dice (dice.js): attack rolls in the dialog, and the roll tray shows above the modal dialog
    page.wait_for_selector("#detail .dsb-blk .dd-roll", timeout=5000)
    page.locator("#detail .dsb-blk .dd-roll").first.click()
    page.wait_for_timeout(300)
    over = page.evaluate("""() => { const t = document.querySelector('.dd-tray'); if (!t || t.hidden) return false;
        const r = t.getBoundingClientRect(); return t.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); }""")
    check(over, "a roll in the stat block dialog shows the dice tray above the dialog")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    check("#beast=" not in page.url, "closing the stat block clears the #beast link")

    # "Full" card view shows small shared stat blocks
    load("?ed=2014&circle=standard&lvl=2&view=full")
    check(page.locator("#list .card .dsb.mini").count() > 0, "full card view shows .dsb.mini stat blocks")
    page.locator("#list .card .dd-roll").first.click()
    page.wait_for_timeout(200)
    check(not page.evaluate("document.querySelector('#detail').open"), "a dice roll inside a card does not open the stat block")
    load("?ed=2014&circle=standard&lvl=2&view=stats")
    check(page.locator("#list .card .cstats .dd-roll").count() > 0, "Stats card view has rollable attacks")

    # Size filter: Tiny shows only Tiny beasts
    load("?ed=2024&circle=standard&lvl=2&sz=Tiny")
    n_tiny = page.locator("#list .card").count()
    check(n_tiny > 0 and "Size: Tiny" in page.inner_text("#sizeSum"), f"Tiny size filter shows beasts ({n_tiny})")

    # starring a beast persists across a reload
    load("?ed=2014&circle=standard&lvl=2")
    first = page.locator("#list .card").first
    bid = first.get_attribute("data-id")
    first.locator(".fav").click()
    page.wait_for_timeout(200)
    load("?ed=2014&circle=standard&lvl=2")
    check(page.locator(f'#list .card[data-id="{bid}"] .fav').get_attribute("aria-pressed") == "true", f"star on {bid} persists after reload")

    # Sources: core books on by default, supplements listed but off
    page.click("#srcSum")
    core = page.locator('#srcList input[data-src="SRD 5.1"]').is_checked()
    volo = page.locator("#srcList input[data-src=\"Volo's Guide to Monsters\"]")
    check(core and volo.count() == 1 and not volo.is_checked(), "Sources: core on, supplements listed but off")
    page.keyboard.press("Escape")

    # Sources bar (shared sources.js v2.0, STYLE 6n): SRD + official facts on by default; OGL and CC BY third-party opt in
    page.evaluate("Object.keys(localStorage).filter(k => k.startsWith('dnd.lic.')).forEach(k => localStorage.removeItem(k))")
    ogl_reqs = []
    page.on("request", lambda r: ogl_reqs.append(r.url) if "lic-ogl" in r.url else None)
    allq = "?ed=2014&circle=moon&lvl=20&locked=1&swarms=1"
    load(allq)
    boxes = page.locator("#licCtl input[data-lic]").evaluate_all("l => l.map(i => [i.dataset.lic, i.checked])")
    check(dict(boxes) == {"std": True, "facts": True, "ogl": False, "third": False}, f"Sources bar: Standard and facts on, OGL/third-party off by default ({boxes})")
    bar = page.locator("#licCtl").inner_text()
    check(page.locator("#licCtl .lic-n").count() == 4 and "252" in bar and "92" in bar, f"each source class shows its count ({bar!r})")
    n_std = page.locator("#list .card").count()
    check(page.locator("#list .card .lic-badge.lic-std, #list .card .lic-badge.lic-facts").count() == n_std, f"default list: each card has an SRD or facts badge ({n_std})")
    page.click("#srcSum"); page.click("#srcAll"); page.keyboard.press("Escape"); page.wait_for_timeout(200)
    check(page.locator("#others .lic-badge.lic-facts").count() > 0, "other-book beasts carry the facts badge")
    page.click("#srcSum"); page.click("#srcCore"); page.keyboard.press("Escape"); page.wait_for_timeout(200)
    page.wait_for_timeout(200)
    check(not ogl_reqs, "the OGL file is not fetched until OGL is ticked")
    page.locator("#licCtl input[data-lic=ogl]").check()
    page.wait_for_function("document.querySelectorAll('#list .card .lic-badge.lic-ogl').length > 200", timeout=15000)
    n_ogl = page.locator("#list .card .lic-badge.lic-ogl").count()
    check(n_ogl == 252 and ogl_reqs and "lic=std.facts.ogl" in page.url, f"OGL loads on demand and adds 252 Beasts ({n_ogl}, link keeps it)")
    page.locator("#licCtl input[data-lic=std]").uncheck()
    page.locator("#licCtl input[data-lic=facts]").uncheck()
    page.wait_for_timeout(300)
    check(page.locator("#list .card .lic-badge.lic-std, #list .card .lic-badge.lic-facts").count() == 0 and page.locator("#list .card").count() == 252
          and page.locator("#othersSec").is_hidden(), "unticking Standard and facts leaves only the OGL Beasts")
    page.locator("#licCtl input[data-lic=ogl]").uncheck()
    page.locator("#licCtl input[data-lic=third]").check()
    page.wait_for_function("document.querySelectorAll('#list .card .lic-badge.lic-third').length > 50", timeout=15000)
    check(page.locator("#list .card").count() == 92, f"Third-party (CC BY / ORC) alone lists the 92 Black Flag Beasts ({page.locator('#list .card').count()})")
    # Books filter: the third-party books are listed under "Third-party" and are on
    page.click("#srcSum")
    check("Third-party" in page.locator("#srcList .src-group").evaluate_all("l => l.map(e => e.textContent)") and page.locator('#srcList input[data-src="Black Flag SRD"]').is_checked(),
          "Books filter lists the Black Flag SRD under Third-party, ticked")
    page.keyboard.press("Escape")

    # Wild Shape limits still apply: a level 2 druid sees only CR 1/4 or lower, no fly or swim (2014), among OGL Beasts too
    load("?ed=2014&circle=standard&lvl=2&lic=ogl")
    crs = page.eval_on_selector_all("#list .card:not(.locked) .cr", "els => els.map(e => e.textContent.trim())")
    check(crs and all(c in CR_OK_LVL2 for c in crs), f"OGL Beasts follow the level 2 CR limit ({sorted(set(crs) - CR_OK_LVL2)})")
    bad = page.evaluate("""() => fetch('data/lic-ogl.json').then(r => r.json()).then(d => {
        const ids = [...document.querySelectorAll('#list .card:not(.locked)[data-id]')].map(c => c.dataset.id);
        return d.beasts.filter(e => ids.includes(e.id)).filter(e => { const s = e.editions['2014'].speed; return s.fly || s.swim; }).map(e => e.name);
    })""")
    check(not bad, f"OGL Beasts follow the 2014 fly/swim limits at level 2 ({bad})")

    # an OGL stat block: full text, DPR, its book and the OGL credit; a deep link loads the class without ticking it
    page.goto(base + "?ed=2014&circle=moon&lvl=20#beast=ogl-akhlut-tob2", wait_until="load")
    page.wait_for_selector("#detail[open] .dsb", timeout=15000)
    body = page.locator("#dBody").inner_text()
    check(page.inner_text("#dTitle") == "Akhlut" and "Pack Tactics" in body and "Open Game License" in body and "Tome of Beasts 2" in body,
          "#beast=ogl-akhlut-tob2 opens the full OGL stat block with its credit")
    check("Damage per round" in body and page.locator("#dBody .lic-badge.lic-ogl").count() == 1, "an OGL stat block shows damage per round and the OGL badge")
    check(not page.locator("#licCtl input[data-lic=ogl]").is_checked(), "a deep link to an OGL beast does not tick OGL")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)

    # Credits: each book's Section 15 / CC BY line and the full OGL; no private box until a pack is loaded
    page.locator("#licCtl [data-lic-credits]").click()
    page.wait_for_selector("dialog.lic-dlg[open]", timeout=3000)
    dlg = page.locator("dialog.lic-dlg").inner_text()
    check("Tome of Beasts 2" in dlg and "Black Flag SRD. Copyright 2023 Open Design LLC" in dlg and "ORC NOTICE" in dlg and "Creative Commons" in dlg, "Credits lists each book's Section 15 line and the Black Flag ORC notice")
    page.locator("dialog.lic-dlg summary").click()
    pre = page.locator("dialog.lic-dlg pre").inner_text()
    check("OPEN GAME LICENSE" in pre.upper() and "15. COPYRIGHT NOTICE" in pre, "Credits carries the full OGL 1.0a with Section 15")
    check(page.locator("#licCtl input[data-lic=private]").count() == 0, "no Private full text box without a loaded pack")
    import os, tempfile
    fake = os.path.join(tempfile.mkdtemp(), "test-pack.json")
    with open(fake, "w", encoding="utf-8") as f:
        json.dump({"v": 1, "kind": "dnd-private-pack", "built": "test", "texts": {"monster": {"cavebear|MM": "TEST PACK TEXT for the Cave Bear."}}}, f)
    page.locator("dialog.lic-dlg input[data-lic-file]").set_input_files(fake)
    page.wait_for_function("document.querySelector('#licCtl input[data-lic=private]')", timeout=5000)
    page.locator("dialog.lic-dlg [data-lic-close]").click()
    check(not page.locator("#licCtl input[data-lic=private]").is_checked(), "a loaded pack adds the Private full text box, unticked")
    page.goto(base + "?ed=2014&circle=moon&lvl=20&lic=std.facts.private#beast=cave-bear", wait_until="load")
    page.wait_for_selector("#detail[open] .dsb", timeout=15000)
    try:  # the pack comes from IndexedDB asynchronously; the card re-renders once it is ready
        page.wait_for_selector("#dBody .lic-text-private", timeout=5000)
    except Exception:
        pass
    priv = page.locator("#dBody .lic-text-private")
    check(priv.count() == 1 and "TEST PACK TEXT" in priv.inner_text(), "with Private ticked, a facts beast shows the pack text, marked private")
    page.keyboard.press("Escape")
    page.evaluate("indexedDB.deleteDatabase('dnd-pack'); Object.keys(localStorage).filter(k => k.startsWith('dnd.lic.')).forEach(k => localStorage.removeItem(k))")

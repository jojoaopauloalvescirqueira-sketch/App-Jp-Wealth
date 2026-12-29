#!/usr/bin/env python3
"""NAV-REF-01: characterize the existing local navigation API, without app boot.

Explicit expectations describe CHG-JPW-PLANNING-THREE-TABS-20261020, including aliases to Consolidado.
The entire source is
loaded into Chromium with real minimal DOM and synthetic UI surfaces. A spy calls
the original navApply; no projection helper is exposed or invoked by this test.
Real renderers, focus and layout preferences need the existing integration tests.
"""
import argparse
import hashlib
import json
from pathlib import Path

from playwright.sync_api import sync_playwright
from notes_launcher_test import launch_options


ROOT = Path(__file__).resolve().parents[1]
SOURCE = "src/js/40-app/01-navigation.js"
# Independent, literal oracle, fixed before the production transformation.
CASES = [
    ("exec", "overview", "forex-consolidated", "forex", "forex-consolidated"),
    ("exec", "panel", "forex-operation", "forex", "forex-operation"),
    ("exec", "accounts", "forex-management-accounts", "forex", "forex-management-accounts"),
    ("exec", "motor", "forex-operation", "forex", "forex-operation"),
    ("exec", "accounting", "management-accounting", "management", "management-accounting"),
    ("exec", "history", "forex-history", "forex", "forex-history"),
    ("fxplan", "overview", "planning", "planning", None),
    ("fxplan", "planning", "planning", "planning", None),
    ("fxplan", "actuals", "planning", "planning", None),
    ("fxplan", "table", "planning", "planning", None),
    ("fxplan", "reference", "planning", "planning", None),
    ("fxplan", "accounts", "planning", "planning", None),
    ("planning", "consolidated", "planning", "planning", None),
    ("planning", "monthly", "planning", "planning", None),
    ("planning", "reference", "planning", "planning", None),
    ("planning", "accounts", "planning", "planning", None),
    ("planning", "start", "planning", "planning", None),
    ("finpes", "overview", "personal-finance", "personal-finance", None),
    ("finpes", "mensal", None, "personal-finance", None),
    ("finpes", "dividas", None, "personal-finance", None),
    ("finpes", "comparativo", None, "personal-finance", None),
    ("finpes", "cenarios", None, "personal-finance", None),
    ("tools", "calendar", "tools-calendar", "tools", "tools-calendar"),
    ("tools", "nocuda", "tools-leverage", "tools", "tools-leverage"),
    ("tools", "leverage", "tools-leverage", "tools", "tools-leverage"),
    ("tools", "minigames", None, "tools", None),
    ("tools", "galton", None, "tools", None),
    ("tools", "time-twins", None, "tools", None),
    ("research", "nocoda", "research-forex", "research", "research-forex"),
    ("research", "pivots", "research-forex", "research", "research-forex"),
    ("research", "stocks-br", "research-forex", "research", "research-forex"),
    ("research", "stocks-global", "research-forex", "research", "research-forex"),
    ("research", "reits", "research-forex", "research", "research-forex"),
    ("research", "others", "research-forex", "research", "research-forex"),
]

LEGACY_PLANNING_VIEWS = {"overview": "consolidated", "planning": "start",
                         "actuals": "monthly", "table": "monthly",
                         "reference": "consolidated", "accounts": "consolidated"}

PRELUDE = r"""
window.__navTest={events:[],reads:0,denied:[],fault:null};
function copy(value){return JSON.parse(JSON.stringify(value));}
function event(kind,extra={}){__navTest.events.push({kind,...extra});}
function snapshot(){return {current:JPWNavigation.current(),
  screens:[...document.querySelectorAll('#appMain > .screen.active')].map(e=>e.id),
  primary:[...document.querySelectorAll('#nav > .tab.active')].map(e=>e.dataset.primary),
  aria:[...document.querySelectorAll('#nav > .tab[aria-current="page"]')].map(e=>e.dataset.primary)};}
for(const [id,name] of Object.entries({exec:'JPWExec',finpes:'JPWFin',planning:'JPWPlanning',research:'JPWResearch',tools:'JPWTools'})){
  const ui={selectView(view){event('select',{surface:id,view,...snapshot()});},
    getView(){event('getView');return 'overview';},deactivate(){}};
  window[name]={get ui(){
    __navTest.reads++; event('resolve',{surface:id});
    if(__navTest.fault==='absent-ui'||(__navTest.fault==='late-ui'&&__navTest.reads===2))return null;
    if(__navTest.fault==='missing-select')return {};
    return ui;
  }};
}
function scheduleNavPill(){event('pill',{current:JPWNavigation.current()});}
window.scrollTo=options=>event('scroll',{options});
function maybeShowOnboardingNavReminder(screen){event('reminder',{screen});}
function syncNavSubState(){event('sub',{current:JPWNavigation.current()});}
function fxSetContextExpanded(expanded){event('context',{expanded});}
// Navigation delegates accepted presentation to 03-main-render.js.
function renderPresentation(options={}){if(options.expandContext)fxSetContextExpanded(true);}
function syncActiveScreen(){event('active',{current:JPWNavigation.current()});}
window.JPWForex={executionBoardUI:{guardNavigation(){return true;},openTool(name){event('tool',{name});}}};
window.openSettingsModal=(leaf)=>event('settings',{leaf});
function forbidden(name){__navTest.denied.push(name);throw new Error('Unexpected access: '+name);}
Object.defineProperty(window,'S',{get(){return forbidden('S');},set(){forbidden('S write');}});
Object.defineProperty(window,'localStorage',{get(){return forbidden('localStorage');}});
Object.defineProperty(window,'sessionStorage',{get(){return forbidden('sessionStorage');}});
window.save=()=>forbidden('save');
Object.defineProperty(window,'JPWFx',{get(){return forbidden('JPWFx');}});
"""

SPY = r"""
const originalApply=navApply;
navApply=function(plan,target){
  if(__navTest.fault==='wrong-identity')plan={...plan,canonical:'forex-overview'};
  event('apply',{plan:copy(plan),target,last:copy(navLastResult)});
  const result=originalApply(plan,target);
  if(__navTest.fault==='duplicate-apply')originalApply(plan,target);
  return __navTest.fault==='false-return'?false:result;
};
window.__exercise=(surface,view)=>{
  __navTest.events=[]; __navTest.reads=0;
  const before=snapshot(), lastBefore=copy(navLastResult);
  const accepted=JPWNavigation.navigateLocal(surface,view);
  return {before,lastBefore,accepted,after:snapshot(),lastAfter:copy(navLastResult),
    events:copy(__navTest.events),reads:__navTest.reads,denied:copy(__navTest.denied)};
};
"""


def plan_for(case):
    surface, view, canonical, primary, child = case
    if surface=="tools" and view in {"minigames","galton","time-twins"}:
        return dict(accepted=True,requested={"minigames":"tools-minigames","galton":"galton-board","time-twins":"time-twins"}[view],source="compatibility",canonical=None,primary="tools",child=None,screen=None,localView=None,action="settings",leaf=view)
    if (surface, view) == ("tools", "nocuda"):
        return dict(accepted=True, requested="tools-nocuda", source="compatibility",
                    canonical=canonical, primary=primary, child=child, screen="tools",
                    localView=dict(surface="tools", view="leverage"), action=None, leaf=None)
    if surface=="exec" and view=="accounting":
        return dict(accepted=True,requested="management-accounting",source="canonical",canonical=canonical,primary=primary,child=child,screen="management",localView=None)
    if surface=="research" and view in {"stocks-br","stocks-global","reits","others"}:
        return dict(accepted=True,requested="research-forex",source="canonical",canonical=canonical,primary=primary,child=child,screen="research",localView=dict(surface="research",view="nocoda"))
    if surface == "fxplan":
        surface, view = "planning", LEGACY_PLANNING_VIEWS[view]
    if surface == "planning" and view in ("reference", "accounts"):
        view = "consolidated"
    if surface == "exec" and view == "overview":
        return dict(accepted=True,requested="exec:overview",source="local",canonical=canonical,primary=primary,child=child,screen="fxconsolidated",localView=None,action="context")
    if surface == "exec" and view == "motor":
        return dict(accepted=True,requested="exec:motor",source="local",canonical=canonical,primary=primary,child=child,screen="exec",localView=dict(surface=surface,view="panel"),action="motor")
    return dict(accepted=True, requested=f"{surface}:{view}",
                source="local" if canonical else "compatibility", canonical=canonical,
                primary=primary, child=child, screen=surface,
                localView=dict(surface=surface, view=view))


def check_success(result, case):
    plan = plan_for(case)
    if plan.get('action')=='settings':
        assert result['accepted'] is True and result['after']==result['before'],result
        assert result['events']==[dict(kind='apply',plan=plan,target=plan['requested'],last=dict(accepted=False,reason='not-applied')),dict(kind='settings',leaf=plan['leaf'])],result
        assert result['reads']==0 and result['denied']==[] and result['lastAfter']==dict(accepted=True,reason=None),result
        return
    applied_surface = plan["localView"]["surface"] if plan["localView"] else plan["screen"]
    current = {k: v for k, v in plan.items() if k not in ("accepted", "action", "leaf")}
    events = result["events"]
    assert result["accepted"] is True, result
    if case[:2]==("exec","accounting") or case[0]=="research" and case[1] in {"stocks-br","stocks-global","reits","others"}:
        is_accounting=case[:2]==("exec","accounting")
        expected_kinds=["apply"]+([] if is_accounting else ["resolve","resolve","select"])+["pill","scroll","reminder","sub"]
        assert [e['kind'] for e in events]==expected_kinds,events
        assert events[0]==dict(kind='apply',plan=plan,target=plan['requested'],last=dict(accepted=False,reason='not-applied')),events
        assert result['after']==dict(current=current,screens=[plan['screen']],primary=[case[3]],aria=[case[3]]),result
        assert result['reads']==(0 if is_accounting else 2) and result['denied']==[]
        assert result['lastAfter']==dict(accepted=True,reason=None)
        return
    if case[:2] == ("tools", "nocuda"):
        assert [event["kind"] for event in events] == [
            "apply", "resolve", "resolve", "resolve", "select", "pill", "scroll", "reminder", "sub"], events
        assert events[0] == dict(kind="apply", plan=plan, target="tools-nocuda",
                                 last=dict(accepted=False, reason="not-applied")), events[0]
        assert all(item["surface"] == "tools" for item in events[1:4])
        assert events[4]["view"] == "leverage" and events[4]["surface"] == "tools"
        assert result["after"] == dict(current=current, screens=["tools"], primary=["tools"], aria=["tools"])
        assert result["reads"] == 3 and result["denied"] == []
        assert result["lastAfter"] == dict(accepted=True, reason=None)
        return
    if case[:2] == ("exec", "overview"):
        assert [e["kind"] for e in events] == ["resolve","apply","pill","scroll","reminder","sub","context","active"], events
        assert events[1] == dict(kind="apply",plan=plan,target="exec",last=dict(accepted=False,reason="not-applied"))
        assert events[2] == dict(kind="pill",current=current)
        assert events[3] == dict(kind="scroll",options=dict(top=0,behavior="smooth"))
        assert events[4] == dict(kind="reminder",screen="fxconsolidated")
        assert events[5] == dict(kind="sub",current=current)
        assert events[6] == dict(kind="context",expanded=True)
        assert events[7] == dict(kind="active",current=current)
        assert result["after"] == dict(current=current,screens=["fxconsolidated"],primary=["forex"],aria=["forex"])
        assert result["reads"] == 1 and result["denied"] == []
        assert result["lastAfter"] == dict(accepted=True,reason=None)
        return
    leaves_planning = result["before"]["current"]["primary"] == "planning" and plan["primary"] != "planning"
    kinds = [
        "resolve", "apply", "resolve", "resolve", "select", "pill",
        "scroll", "reminder", "sub"] + (["tool"] if case[:2] == ("exec","motor") else []) + ["active"]
    # navApply probes the draft guard after checking the destination.
    # Leaving Planning also resolves its UI to deactivate the surface.
    in_planning = result["before"]["current"]["primary"] == "planning"
    shift = int(in_planning) + int(leaves_planning)
    if shift:
        kinds[3:3] = ["resolve"] * shift
        assert events[3:3+shift] == [dict(kind="resolve", surface="planning")] * shift, events
    assert [e["kind"] for e in events] == kinds, events
    assert events[1] == dict(kind="apply", plan=plan, target=applied_surface,
                             last=dict(accepted=False, reason="not-applied")), events[1]
    assert result["reads"] == 3 + shift
    assert events[4 + shift] == dict(kind="select", surface=applied_surface, view=plan["localView"]["view"],
                             current=result["before"]["current"], screens=[plan["screen"]],
                             primary=[case[3]], aria=[case[3]]), events[4 + shift]
    assert events[5 + shift] == dict(kind="pill", current=current)
    assert events[6 + shift] == dict(kind="scroll", options=dict(top=0, behavior="smooth"))
    assert events[7 + shift] == dict(kind="reminder", screen=plan["screen"])
    assert events[8 + shift] == dict(kind="sub", current=current)
    if case[:2] == ("exec","motor"):
        assert events[9 + shift] == dict(kind="tool",name="motor")
    assert events[-1] == dict(kind="active", current=current)
    assert result["after"] == dict(current=current, screens=[plan["screen"]],
                                    primary=[case[3]], aria=[case[3]])
    assert result["lastAfter"] == dict(accepted=True, reason=None)
    assert result["denied"] == []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=ROOT)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    source = (args.source_root / SOURCE).read_text(encoding="utf-8")
    records, failures, blocked = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**launch_options())
        context = browser.new_context(service_workers="block")

        def abort(route):
            blocked.append(route.request.url)
            route.abort()

        context.route("**/*", abort)

        def new_page():
            page = context.new_page()
            page.on("pageerror", lambda error: failures.append(f"pageerror: {error}"))
            page.on("console", lambda message: failures.append(f"console: {message.text}")
                    if message.type == "error" else None)
            tabs = "".join(f'<button class="tab" data-primary="{p}" data-route="{p}">{p}</button>'
                           for p in ("dashboard", "research", "management", "forex", "planning", "personal-finance", "alladin", "tools"))
            screens = "".join(f'<section class="screen{a}" id="{s}"><h1>{s}</h1></section>'
                              for s, a in [("dash", " active"), ("exec", ""), ("planning", ""),
                                           ("finpes", ""), ("research", ""), ("management", ""),
                                           ("alladin", ""), ("check", ""), ("contas", ""), ("fxconsolidated", ""), ("tools", "")])
            page.set_content(f'<nav id="nav">{tabs}</nav><main id="appMain">{screens}</main>')
            page.add_script_tag(content=PRELUDE)
            page.add_script_tag(content=source)
            page.add_script_tag(content=SPY)
            assert page.evaluate("Object.keys(JPWNavigation)") == [
                "routes", "children", "resolve", "navigate", "navigateLocal", "current", "subscribe", "focusCurrentScreen"]
            return page

        def run(name, function):
            try:
                function()
                print(f"PASS {name}", flush=True)
            except Exception as error:
                failures.append(f"{name}: {error}")
                print(f"FAIL {name}: {error}", flush=True)

        page = new_page()
        for case in CASES:
            def valid(case=case):
                # Sequential destinations plus immediate repetition, no fake deduplication.
                for repetition in range(2):
                    result = page.evaluate("([s,v])=>__exercise(s,v)", list(case[:2]))
                    records.append(dict(name=f"{case[0]}:{case[1]}:{repetition}", result=result))
                    check_success(result, case)
            run(f"{case[0]}:{case[1]} + repeat", valid)
        page.close()

        def planning_draft_refusal():
            p = new_page()
            try:
                assert p.evaluate("JPWNavigation.navigateLocal('planning','monthly')")
                p.evaluate("JPWPlanning.ui.guardNavigation = () => false")
                for surface, view in [("planning","start"), ("exec","accounts")]:
                    result = p.evaluate("([s,v]) => __exercise(s,v)", [surface, view])
                    assert result["accepted"] is False and result["before"] == result["after"], result
                    assert result["lastAfter"] == dict(accepted=False, reason="unsaved-planning-draft")
                    assert not result["denied"] and all(ev["kind"] in {"apply","resolve"} for ev in result["events"])
            finally:
                p.close()
        run("Planning guard preserves draft on internal and external refusal", planning_draft_refusal)

        def relocated_lab_alias():
            p=new_page()
            try:
                result=p.evaluate("__exercise('research','probability-lab')")
                records.append(dict(name='research:probability-lab Settings relocation',result=result))
                expected=dict(accepted=True,requested='probability-lab',source='compatibility',canonical=None,primary='tools',child=None,screen=None,localView=None,action='settings',leaf='galton')
                assert result['accepted'] is True and result['after']==result['before'],result
                assert result['events']==[dict(kind='apply',plan=expected,target='probability-lab',last=dict(accepted=False,reason='not-applied')),dict(kind='settings',leaf='galton')],result
                assert result['reads']==0 and result['denied']==[] and result['lastAfter']==dict(accepted=True,reason=None),result
            finally:p.close()
        run('legacy Lab opens Settings game without data access',relocated_lab_alias)

        def relocated_calendar_alias():
            p = new_page()
            try:
                p.evaluate("JPWNavigation.navigateLocal('research','pivots')")
                result = p.evaluate("__exercise('research','calendar')")
                records.append(dict(name="research:calendar relocation", result=result))
                assert result["accepted"] is True
                expected = dict(canonical="tools-calendar", requested="tools-calendar", source="canonical",
                                primary="tools", child="tools-calendar", screen="tools",
                                localView=dict(surface="tools", view="calendar"))
                assert result["after"] == dict(current=expected, screens=["tools"], primary=["tools"], aria=["tools"])
                assert [e["kind"] for e in result["events"]] == [
                    "apply", "resolve", "resolve", "select", "pill", "scroll", "reminder", "sub"]
                assert result["reads"] == 2 and result["denied"] == []
                assert result["lastAfter"] == dict(accepted=True, reason=None)
            finally:
                p.close()
        run("legacy research:calendar redirects once to Tools without data access", relocated_calendar_alias)

        negatives = [("unknown", "overview"), ("alladin", "overview"), (None, "overview"),
                     ("exec", "unknown"), ("exec", None), ("exec", ""), ("exec", 0),
                     ("exec", "@current"), ("finpes", "panel"), ("research", "overview"), ("tools", "pivots"),
                     ("planning", "overview"), ("planning", None), ("fxplan", "unknown")]
        for surface, view in negatives:
            def negative(surface=surface, view=view):
                p = new_page()
                try:
                    # Establish a prior successful non-default state/result.
                    p.evaluate("JPWNavigation.navigateLocal('exec','motor')")
                    result = p.evaluate("([s,v])=>__exercise(s,v)", [surface, view])
                    records.append(dict(name=f"guard:{surface}:{view}", result=result))
                    assert result["accepted"] is False
                    assert result["after"] == result["before"]
                    assert result["lastAfter"] == result["lastBefore"]
                    assert [e["kind"] for e in result["events"]] == (
                        ["resolve"] if surface in ("exec", "finpes", "fxplan", "planning", "research", "tools") else [])
                    assert not result["denied"]
                finally:
                    p.close()
            run(f"guard {surface!r}:{view!r}", negative)

        for fault in ("absent-ui", "missing-select", "late-ui", "missing-screen", "missing-primary"):
            def unavailable(fault=fault):
                p = new_page()
                try:
                    p.evaluate("JPWNavigation.navigateLocal('finpes','mensal')")
                    p.evaluate("f=>__navTest.fault=f", fault)
                    if fault == "missing-screen":
                        p.evaluate("document.getElementById('exec').remove()")
                    if fault == "missing-primary":
                        p.evaluate("document.querySelector('[data-primary=forex]').remove()")
                    result = p.evaluate("__exercise('exec','history')")
                    records.append(dict(name=fault, result=result))
                    assert result["accepted"] is False
                    assert result["after"] == result["before"]
                    if fault in ("absent-ui", "missing-select"):
                        assert [e["kind"] for e in result["events"]] == ["resolve"]
                        assert result["lastAfter"] == result["lastBefore"]
                    else:
                        kinds = ["resolve", "apply"] + (["resolve"] if fault == "late-ui" else [])
                        assert [e["kind"] for e in result["events"]] == kinds
                        assert result["events"][1]["plan"] == plan_for(CASES[5])
                        assert result["events"][1]["target"] == "exec"
                        assert result["lastAfter"] == dict(accepted=False, reason="unavailable-target")
                    assert not result["denied"]
                finally:
                    p.close()
            run(fault, unavailable)

        def canonical_history():
            p = new_page()
            try:
                assert p.evaluate("JPWNavigation.navigate('forex-reconciliation')") is True
                assert p.evaluate("JPWNavigation.current()") == dict(
                    canonical="management-accounting", requested="forex-reconciliation", source="compatibility",
                    primary="management", child="management-accounting", screen="management",localView=None), p.evaluate("JPWNavigation.current()")
                result = p.evaluate("__exercise('exec','history')")
                check_success(result, CASES[5])
                records.append(dict(name="canonical-contab/local-exec", result=result))
            finally:
                p.close()
        run("canonical Apuracao != local history", canonical_history)

        def returned_flag():
            p = new_page()
            try:
                p.evaluate("__navTest.fault='false-return'")
                result = p.evaluate("__exercise('exec','motor')")
                check_success(result, CASES[3])  # navApply return differs from navLastResult.
                records.append(dict(name="return-from-last-result", result=result))
            finally:
                p.close()
        run("public return derives from last result", returned_flag)

        for fault in ("wrong-identity", "duplicate-apply"):
            def counterexample(fault=fault):
                p = new_page()
                try:
                    p.evaluate("f=>__navTest.fault=f", fault)
                    result = p.evaluate("__exercise('exec','history')")
                    detected = False
                    try:
                        check_success(result, CASES[5])
                    except AssertionError:
                        detected = True
                    records.append(dict(name=f"counterexample:{fault}", detected=detected, result=result))
                    assert detected, "The unchanged oracle missed the synthetic violation"
                finally:
                    p.close()
            run(f"oracle detects {fault}", counterexample)
        browser.close()
    if blocked:
        failures.append(f"Unexpected network requests: {blocked}")
    report = dict(source_root=str(args.source_root.resolve()),
                  source_sha256=hashlib.sha256(source.encode()).hexdigest(),
                  test_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  valid_pairs=len(CASES), observations=records, network_attempts=blocked, failures=failures)
    if args.evidence:
        # Do not overwrite previous runs. The caller provides the existing evidence directory.
        with args.evidence.open("x", encoding="utf-8") as output:
            json.dump(report, output, ensure_ascii=False, indent=2)
            output.write("\n")
    for failure in failures:
        print(f"PRODUCT_FAIL: {failure}")
    print(f"{'FAIL' if failures else 'PASS'}: {len(CASES)} valid pairs + repetition, "
          f"{len(negatives)} guards, 5 unavailable paths, canonical distinction, return and 2 counterexamples")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

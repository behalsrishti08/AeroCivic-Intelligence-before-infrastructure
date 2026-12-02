"""Preliminary planning only; no certification or regulatory approval."""
from dataclasses import dataclass
from math import isfinite

@dataclass(frozen=True)
class Finding:
    id: str
    status: str
    detail: str
    source: str

SOURCE = 'FDOT AAM Land Use Compatibility and Site Approval Guidebook, Sep 2024'

def positive(x):
    return isinstance(x, (int,float)) and not isinstance(x,bool) and isfinite(x) and x > 0

def compatibility(aircraft_d_m, available_width_m, available_length_m, required_factor=None, rule_source=None):
    """User-supplied verified geometry criterion; not a built-in FAA standard."""
    if not rule_source or not all(positive(x) for x in (aircraft_d_m,available_width_m,available_length_m,required_factor)):
        return Finding('geometry','unknown','Missing or invalid dimensions or sourced criterion',rule_source or SOURCE)
    required = aircraft_d_m * required_factor
    if not isfinite(required):
        return Finding('geometry','unknown','Invalid computed dimension',rule_source)
    ok = min(available_width_m,available_length_m) >= required
    return Finding('geometry','meets_screen' if ok else 'gap',f'Required {required:g} m on both axes; available {available_width_m:g} x {available_length_m:g} m. Geometry only.',rule_source)

def reuse(facility_type, separate_parking=None, charging_verified=None, permission_verified=None):
    if facility_type not in ('airport','heliport','vertiport'):
        return [Finding('facility','unknown','Facility type unverified',SOURCE)]
    return [Finding(k,'meets_screen' if v is True else 'gap' if v is False else 'unknown',d,SOURCE+' pp. 7–10') for k,v,d in [('parking',separate_parking,'Separate parking availability; relevant to high-throughput concept'),('charging',charging_verified,'Charging availability for proposed operation'),('permission',permission_verified,'Facility access permission for proposed operation')]]

def applicability(piloted, facility_type):
    if piloted is False:
        return Finding('applicability','outside_scope','Guidebook excludes autonomous operations',SOURCE+' p. 2')
    if piloted is not True or facility_type not in ('airport','heliport','vertiport','off_airport'):
        return Finding('applicability','unknown','Operation or facility type not established',SOURCE+' p. 2')
    return Finding('applicability','applicable_guidance','Guidebook relevant to preliminary planning; verify current rules and project-specific obligations',SOURCE+' p. 2')

PLANNING_FIELDS = ('footprint','throughput','utilities','emergency_response','land_use','zoning','aviation_inventory','approach_departure','multimodal')

def evidence_gaps(evidence):
    """Evidence references are caller-supplied, not independently authenticated."""
    return [Finding(k,'reference_present' if isinstance(evidence.get(k),str) and evidence[k].strip() else 'unknown','Reference supplied; substantive review pending' if isinstance(evidence.get(k),str) and evidence[k].strip() else 'Evidence reference missing',SOURCE+' p. 6') for k in PLANNING_FIELDS]

def readiness(findings):
    findings=list(findings)
    if not findings: return 'insufficient_evidence'
    if any(f.status=='outside_scope' for f in findings): return 'outside_scope'
    if any(f.status=='gap' for f in findings): return 'identified_gaps'
    if any(f.status=='unknown' for f in findings): return 'insufficient_evidence'
    return 'preliminary_review_only'

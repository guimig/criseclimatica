"""Coverage of nominal generation slots, not continuous uptime or trigger logs."""
from __future__ import annotations

from datetime import datetime, timezone
from .analysis import iso, moment

SLOT_MINUTES=30
SLOT_SECONDS=SLOT_MINUTES*60
KEEP_SLOTS=30*24*60//SLOT_MINUTES
KIND='nominal_generation_slots_not_continuous_availability'


def _slot(stamp):
    t=moment(stamp)
    if not t:
        raise ValueError('Invalid publication cadence time')
    return int(t.timestamp()//SLOT_SECONDS)


def _stamp(slot):
    return iso(datetime.fromtimestamp(slot*SLOT_SECONDS,timezone.utc))


def _build(start,current,slots,continuity):
    closed=[s for s in slots if s<current]
    expected=current-start
    return {'kind':KIND,'version':1,'slot_minutes':SLOT_MINUTES,'retention_slots':KEEP_SLOTS,
            'continuity_status':continuity,'first_slot_at':_stamp(start),'open_slot_at':_stamp(current),
            'observed_slot_ids':slots,'closed_slots_expected':expected,
            'closed_slots_observed':len(closed),'closed_slots_without_generation':expected-len(closed),
            'note':'Publication generations retained in nominal UTC slots; extra runs do not increase slot coverage. Not proof of continuous CDN availability or cause of a missing slot.'}


def validate_cadence(data,stamp,*,fixture=False):
    if fixture:
        if data is not None:
            raise ValueError('Fixture cannot establish publication cadence')
        return
    current=_slot(stamp)
    if (not isinstance(data,dict) or data.get('kind')!=KIND or data.get('version')!=1
            or data.get('slot_minutes')!=SLOT_MINUTES or data.get('retention_slots')!=KEEP_SLOTS
            or data.get('continuity_status') not in ('initialized','continued','restarted_after_unavailable')):
        raise ValueError('Invalid publication cadence contract')
    start=_slot(data.get('first_slot_at'))
    slots=data.get('observed_slot_ids')
    if (not current-KEEP_SLOTS+1<=start<=current or not isinstance(slots,list) or not slots or len(slots)>KEEP_SLOTS
            or any(type(s) is not int or not start<=s<=current for s in slots)
            or slots!=sorted(set(slots)) or slots[-1]!=current
            or data!=_build(start,current,slots,data['continuity_status'])):
        raise ValueError('Invalid publication cadence coverage')


def summarize_cadence(stamp,*,previous=None,previous_unavailable=False,fixture=False):
    if fixture:
        return None
    current=_slot(stamp)
    start=current
    slots={current}
    continuity='restarted_after_unavailable' if previous_unavailable else 'initialized'
    if previous:
        old=previous.get('publication_cadence')
        if old is not None:
            validate_cadence(old,previous['generated_at'])
            old_slot=_slot(previous['generated_at'])
            if old_slot>current:
                raise ValueError('Future publication cadence')
            start=max(_slot(old['first_slot_at']),current-KEEP_SLOTS+1)
            slots.update(s for s in old['observed_slot_ids'] if s>=start)
            continuity=old['continuity_status'] if previous['generated_at']==stamp else 'continued'
    result=_build(start,current,sorted(slots),continuity)
    validate_cadence(result,stamp)
    return result

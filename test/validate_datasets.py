#!/usr/bin/env python3
"""Read-only validation of the attached synthetic INR dataset (Python 3.9+).

Usage:
  python validate_datasets.py --data-dir .
  python validate_datasets.py --data-dir . --require-fixtures

Checks the main pair and any fixtures directory. --require-fixtures fails if
fixtures are absent. Exit 0 = all requested checks passed; exit 1 = failures.
No generator import, external dependencies, data repairs, or file writes.
Logical CSV record numbers include the header as record 1 (not physical lines).
The January-June 2026 deliberate scenarios are checked independently of labels
and expected totals. Invalid fixtures pass only when their errors AND isolated
changes exactly match the manifest and clean source; no totals are computed.
"""
import argparse
import calendar
import csv
import json
import re
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

COLUMNS = ['transaction_id', 'date', 'description', 'amount', 'currency', 'direction', 'status']
START, END = date(2026, 1, 1), date(2026, 6, 30)
MONTHS = [f'2026-{m:02d}' for m in range(1, 7)]
TOP_KEYS = ['schema_version', 'dataset_id', 'provenance', 'evaluation_policy',
            'canonical_merchants', 'transaction_labels', 'recurring_groups',
            'price_change_events', 'possible_service_overlaps', 'retry_relationships',
            'refund_relationships', 'expected_posted_spending_totals']


def money(n):
    return ('-' if n < 0 else '') + f'{abs(n)//100}.{abs(n)%100:02d}'


class Report:
    def __init__(self, name):
        self.name, self.errors, self.checks = name, [], 0

    def check(self, condition, message):
        self.checks += 1
        if not condition:
            self.errors.append(message)
        return bool(condition)

    def show(self):
        print(f"{'FAIL' if self.errors else 'PASS'} {self.name}: {self.checks} checks, {len(self.errors)} errors")
        for error in self.errors:
            print('  ERROR: ' + error)


def load_json(path):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError(f'duplicate JSON key {k!r}')
            result[k] = v
        return result
    def invalid_constant(value):
        raise ValueError(f'nonfinite JSON number {value}')
    with path.open(encoding='utf-8') as f:
        return json.load(f, object_pairs_hook=unique, parse_constant=invalid_constant)


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f, strict=True)
        header = reader.fieldnames
        rows = list(reader)
    return header, rows


def field_errors(header, rows):
    """Independent implementation of the documented invalid-fixture contract."""
    errors = []
    def add(n, field, code, message):
        errors.append({'row_number': n, 'field': field, 'code': code, 'message': message})
    if header != COLUMNS:
        add(1, 'header', 'INVALID_SCHEMA', f'Use exactly {COLUMNS}; got {header!r}')
        return errors
    seen = set()
    for n, row in enumerate(rows, 2):
        if None in row or any(v is None for v in row.values()):
            add(n, 'row', 'INVALID_COLUMN_COUNT', 'Supply exactly seven fields.')
            continue
        tid = row['transaction_id']
        if not tid.strip():
            add(n, 'transaction_id', 'MISSING_TRANSACTION_ID', 'Supply a nonempty identifier.')
        elif tid in seen:
            add(n, 'transaction_id', 'DUPLICATE_TRANSACTION_ID', f'Identifier {tid!r} already occurred; use unique IDs.')
        else:
            seen.add(tid)
        raw = row['date']
        if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', raw):
            add(n, 'date', 'INVALID_DATE_FORMAT', 'Use YYYY-MM-DD.')
        else:
            try:
                d = date.fromisoformat(raw)
            except ValueError:
                add(n, 'date', 'INVALID_CALENDAR_DATE', f'{raw!r} is not a calendar date.')
            else:
                if not START <= d <= END:
                    add(n, 'date', 'DATE_OUTSIDE_WINDOW', 'Date must be within 2026-01-01 through 2026-06-30.')
        if not row['description'].strip():
            add(n, 'description', 'MISSING_DESCRIPTION', 'Supply a merchant description.')
        raw = row['amount']
        if not re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?', raw):
            add(n, 'amount', 'INVALID_AMOUNT', 'Use a numeric amount, e.g. 129.00.')
        elif Decimal(raw) <= 0:
            add(n, 'amount', 'AMOUNT_NOT_POSITIVE', 'Use a positive magnitude; direction carries the sign.')
        elif not re.fullmatch(r'[0-9]+\.[0-9]{2}', raw):
            add(n, 'amount', 'INVALID_AMOUNT_FORMAT', 'Use exactly two decimal places.')
        for field, allowed in [('currency', ('INR',)), ('direction', ('debit', 'credit')), ('status', ('posted', 'pending', 'failed'))]:
            if row[field] not in allowed:
                add(n, field, 'INVALID_' + field.upper(), f'Use one of {allowed}; got {row[field]!r}.')
    return errors


def totals(rows):
    debit = sum(r['paise'] for r in rows if r['status'] == 'posted' and r['direction'] == 'debit')
    credit = sum(r['paise'] for r in rows if r['status'] == 'posted' and r['direction'] == 'credit')
    return {k: {'amount_paise': v, 'amount_inr': money(v)} for k, v in
            [('gross_posted_debits', debit), ('gross_posted_credits', credit), ('net_posted_outflow', debit-credit)]}


def accounting(rows):
    return {'currency': 'INR', 'overall': totals(rows), 'monthly': [
        {'month': m, **totals([r for r in rows if r['date'][:7] == m])} for m in MONTHS]}


def compare(actual, expected, path, report):
    """Show the exact differing total/metadata path, including missing keys."""
    if isinstance(actual, dict) and isinstance(expected, dict):
        for k in sorted(actual.keys() | expected.keys()):
            if k not in actual or k not in expected:
                report.check(False, f'{path}.{k}: missing or unexpected key.')
            else:
                compare(actual[k], expected[k], path + '.' + k, report)
    elif isinstance(actual, list) and isinstance(expected, list):
        report.check(len(actual) == len(expected), f'{path}: expected {len(actual)} entries, got {len(expected)}.')
        for i, (a, e) in enumerate(zip(actual, expected)):
            compare(a, e, f'{path}[{i}]', report)
    else:
        report.check(type(actual) is type(expected) and actual == expected,
                     f'{path}: CSV-derived/required value {actual!r}, ground truth has {expected!r}.')


def indexed(items, key, report):
    result = {}
    for item in items:
        identity = item[key]
        report.check(identity not in result, f'Ground truth has duplicate {key} {identity!r}.')
        result[identity] = item
    return result


def signature(row):
    return row['date'], row['paise'], row['direction'], row['status']


def validate_valid(directory, report):
    header, rows = read_csv(directory / 'transactions.csv')
    errors = field_errors(header, rows)
    for e in errors:
        report.check(False, f"record {e['row_number']} {e['field']} [{e['code']}]: {e['message']}")
    report.check(bool(rows), 'CSV must contain transactions.')
    if errors or not rows:
        print('  Totals withheld because CSV validation failed.')
        return
    for row in rows:
        whole, fraction = row['amount'].split('.')
        row['paise'] = int(whole)*100 + int(fraction)
        report.check(bool(re.fullmatch(r'TXN[0-9]{6,}', row['transaction_id'])), f"ID {row['transaction_id']!r}: expected TXN followed by at least six digits.")
    gt = load_json(directory / 'ground_truth.json')
    if not report.check(isinstance(gt, dict) and set(gt) == set(TOP_KEYS), f'Ground truth requires exactly these top-level keys: {TOP_KEYS}.'):
        return
    by_id = {r['transaction_id']: r for r in rows}
    labels = indexed(gt['transaction_labels'], 'transaction_id', report)
    merchants = indexed(gt['canonical_merchants'], 'merchant_id', report)
    groups = indexed(gt['recurring_groups'], 'recurring_group_id', report)
    report.check(set(labels) == set(by_id), f'Label coverage mismatch: missing {sorted(set(by_id)-set(labels))}, unknown {sorted(set(labels)-set(by_id))}.')
    def references(obj, path='ground_truth'):
        if isinstance(obj, dict):
            for key, value in obj.items():
                p = path + '.' + key
                if key.endswith('transaction_id'):
                    report.check(value in by_id, f'{p}: unknown transaction {value!r}.')
                elif key.endswith('transaction_ids'):
                    report.check(isinstance(value, list) and all(v in by_id for v in value), f'{p}: contains unknown transaction IDs.')
                elif key in ('merchant_id', 'recurring_group_id'):
                    valid = merchants if key == 'merchant_id' else groups
                    report.check(value in valid or (key == 'recurring_group_id' and value is None), f'{p}: unknown reference {value!r}.')
                elif key in ('merchant_ids', 'recurring_group_ids'):
                    valid = merchants if key == 'merchant_ids' else groups
                    report.check(all(v in valid for v in value), f'{p}: unknown references.')
                references(value, p)
        elif isinstance(obj, list):
            for i, value in enumerate(obj):
                references(value, f'{path}[{i}]')
    references(gt)
    if report.errors:
        return  # broken references cannot safely support semantic checks
    compare(START.isoformat(), gt['provenance']['observation_start'], 'provenance.observation_start', report)
    compare(END.isoformat(), gt['provenance']['observation_end'], 'provenance.observation_end', report)
    for key in ('actual_transaction_count', 'target_transaction_count'):
        compare(len(rows), gt['provenance'][key], 'provenance.' + key, report)
    owner = {}
    for mid, merchant in merchants.items():
        for alias in merchant['aliases']:
            report.check(alias not in owner or owner[alias] == mid, f'Alias {alias!r} belongs to multiple merchants.')
            owner[alias] = mid
    for tid, row in by_id.items():
        mid = labels[tid]['merchant_id']
        report.check(owner.get(row['description']) == mid, f'{tid}: raw description {row["description"]!r} is not an alias of {mid}.')
    observed = Counter(l['scenario_id'] for l in labels.values())
    compare(dict(sorted(observed.items())), gt['provenance']['scenario_counts'], 'provenance.scenario_counts', report)
    scenario = {s: [r for r in rows if labels[r['transaction_id']]['scenario_id'] == s] for s in list('ABCDEFGHIJKL') + ['BACKGROUND']}
    names = dict(zip('ABCDEFGHIJKL', ['StreamNest','NoteHarbor','CloudCrate','PixelForge Store','FreshBasket','Maple Court Housing','ViewBloom','TuneTrail','FitOrbit','LearnLoom','TaskPebble','PendingCart']))
    for s, name in names.items():
        report.check(all(merchants[labels[r['transaction_id']]['merchant_id']]['canonical_name']==name for r in scenario[s]), f'Scenario {s}: transactions must map to canonical merchant {name}.')
    report.check(set(observed) == set(names) | {'BACKGROUND'}, 'Unexpected or missing scenario IDs.')
    expected_counts = dict(zip('ABCDEFGHIJKL', [6, 6, 6, 1, 26, 6, 6, 7, 7, 4, 1, 1]))
    for s, count in expected_counts.items():
        report.check(len(scenario[s]) == count, f'Scenario {s}: requires {count} transactions, found {len(scenario[s])}.')
    # Approved specification, independent of generator functions and truth values.
    for s, day, amount in [('A',5,29900),('B',10,19900),('C',15,14900),('F',1,1200000),('G',7,34900),('H',20,12900),('I',25,49900)]:
        required = []
        for m in range(1, 7):
            amount_now = 17900 if s == 'C' and m >= 4 else amount
            if s == 'H' and m == 3:
                required.extend([('2026-03-20',amount_now,'debit','failed'),('2026-03-22',amount_now,'debit','posted')])
            else:
                required.append((date(2026,m,day).isoformat(),amount_now,'debit','posted'))
            if s == 'I' and m == 5:
                required.append(('2026-05-25',amount_now,'debit','posted'))
        actual = Counter(map(signature, scenario[s]))
        needed = Counter(required)
        report.check(actual == needed, f'Scenario {s}: missing {list((needed-actual).elements())}; unexpected {list((actual-needed).elements())}.')
    fixed = {'D':[('2026-02-12',249900,'debit','posted')],
             'J':[('2026-02-08',79900,'debit','posted'),('2026-02-11',79900,'credit','posted'),('2026-04-08',79900,'debit','posted'),('2026-04-12',30000,'credit','posted')],
             'K':[('2026-06-18',24900,'debit','posted')], 'L':[('2026-06-30',45900,'debit','pending')]}
    for s, required in fixed.items():
        report.check(Counter(map(signature,scenario[s])) == Counter(required), f'Scenario {s}: expected dates/amounts/directions/statuses {required}.')
    saturdays = [(START+timedelta(days=i)).isoformat() for i in range((END-START).days+1) if (START+timedelta(days=i)).weekday() == 5]
    report.check(Counter(r['date'] for r in scenario['E']) == Counter(saturdays), 'Scenario E: require exactly one grocery purchase every Saturday.')
    report.check(all(85000 <= r['paise'] <= 145000 and r['status']=='posted' and r['direction']=='debit' for r in scenario['E']), 'Scenario E: posted debit amounts must be INR 850.00–1450.00.')
    note_aliases = ['NOTEHARBOR', 'NOTEHARBOR.APP', 'NOTEHARBOR IN 8X4F2']
    if gt['provenance'].get('fixture_type') == 'messy':
        # Each messy variant contains its original alias; raw strings remain intact.
        found = {a for a in note_aliases if any(a.lower() in r['description'].lower() for r in scenario['B'])}
    else:
        found = {r['description'] for r in scenario['B']}
    report.check(found == set(note_aliases), 'Scenario B: all three approved NoteHarbor aliases must appear.')
    report.check(len({labels[r['transaction_id']]['merchant_id'] for r in scenario['B']}) == 1, 'NoteHarbor aliases must link to one canonical merchant.')
    report.check(set(groups) == {'RG_'+s for s in 'ABCFGHIE'}, 'Require all eight approved recurring groups.')
    for gid, group in groups.items():
        expected_scenario = gid.removeprefix('RG_')
        success = group['successful_payment_transaction_ids']
        related = group['related_transaction_ids']
        report.check(len(success) == len(set(success)) and not set(success)&set(related), f'{gid}: duplicate or overlapping successful/related IDs.')
        report.check(len(success) == group['expected_successful_billing_cycles'], f'{gid}: billing-cycle count mismatch.')
        labeled = {tid for tid, label in labels.items() if label['recurring_group_id'] == gid}
        report.check(labeled == set(success+related), f'{gid}: group membership differs from transaction labels.')
        report.check(all(labels[t]['merchant_id'] == group['merchant_id'] for t in success+related), f'{gid}: mixed merchant labels.')
        report.check(all(labels[t]['scenario_id']==expected_scenario for t in success+related), f'{gid}: transactions belong to the wrong scenario.')
        report.check(all(by_id[t]['status']=='posted' and by_id[t]['direction']=='debit' for t in success), f'{gid}: successful cycles must be posted debits.')
        if group['recurrence_type'] == 'monthly':
            report.check(Counter(by_id[t]['date'][:7] for t in success) == Counter(MONTHS), f'{gid}: require one successful cycle each month.')
            for tid in success:
                row = by_id[tid]; d = date.fromisoformat(row['date'])
                scheduled = date(d.year,d.month,min(group['scheduled_day'],calendar.monthrange(d.year,d.month)[1])).isoformat()
                retry = next((x for x in gt['retry_relationships'] if x['retry_transaction_id']==tid), None)
                actual_schedule = by_id[retry['failed_transaction_id']]['date'] if retry else row['date']
                report.check(actual_schedule == scheduled, f'{gid}/{tid}: billing attempt must fall on {scheduled}; got {actual_schedule}.')
        elif group['recurrence_type'] == 'weekly':
            report.check(group['scheduled_weekday']=='Saturday' and Counter(by_id[t]['date'] for t in success)==Counter(saturdays), f'{gid}: weekly schedule must cover every Saturday.')
        else:
            report.check(False, f'{gid}: unsupported recurrence_type.')
        if group['amount_pattern']=='fixed':
            report.check(len({by_id[t]['paise'] for t in success})==1, f'{gid}: fixed charges changed amount.')
    report.check(len(gt['price_change_events']) == 1, 'Require one sustained price increase event.')
    for event in gt['price_change_events']:
        before, after = event['baseline_transaction_ids'], event['higher_transaction_ids']
        report.check(bool(before) and len(after)>=2, 'Price event requires baseline and at least two higher charges.')
        report.check(event['previous_amount_paise']==14900 and event['new_amount_paise']==17900 and event['increase_amount_paise']==3000, 'CloudCrate must rise from INR 149.00 to INR 179.00 (+30.00).')
        report.check(set(before+after)==set(groups[event['recurring_group_id']]['successful_payment_transaction_ids']), 'Price event must partition all successful group charges.')
        for ids, amount in [(before,event['previous_amount_paise']),(after,event['new_amount_paise'])]:
            report.check(all(by_id[t]['paise']==amount and labels[t]['merchant_id']==event['merchant_id'] for t in ids), f'{event["event_id"]}: amount or merchant mismatch.')
        first = by_id[event['first_higher_transaction_id']]
        report.check(first['date']==event['first_higher_charge_date']=='2026-04-15' and first['transaction_id'] in after, 'First higher CloudCrate charge must be 2026-04-15.')
        report.check(all(by_id[t]['date']<first['date'] for t in before) and all(by_id[t]['date']>=first['date'] for t in after), 'Price baseline/higher chronology is inconsistent.')
        pct = (Decimal(event['new_amount_paise']-event['previous_amount_paise'])/Decimal(event['previous_amount_paise'])*100).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
        compare(str(pct), event['increase_percentage'], 'price.increase_percentage', report)
    report.check(len(gt['retry_relationships'])==1, 'Require one failed-payment/retry relationship.')
    for rel in gt['retry_relationships']:
        failed, retry = by_id[rel['failed_transaction_id']], by_id[rel['retry_transaction_id']]
        report.check(failed['status']=='failed' and retry['status']=='posted' and failed['direction']==retry['direction']=='debit' and failed['paise']==retry['paise'] and failed['date']<retry['date'], f'{rel["relationship_id"]}: require failed debit followed by equal posted retry.')
        report.check(all(labels[r['transaction_id']]['merchant_id']==rel['merchant_id'] for r in [failed,retry]), f'{rel["relationship_id"]}: merchant mismatch.')
        compare(totals([failed,retry])['gross_posted_debits']['amount_paise'], rel['posted_spending_paise'], 'retry.posted_spending_paise', report)
        compare(1,rel['expected_successful_payment_count'],'retry.expected_successful_payment_count',report)
    report.check(len(gt['refund_relationships'])==2, 'Require full and partial refund relationships.')
    for rel in gt['refund_relationships']:
        original, refund = by_id[rel['original_transaction_id']], by_id[rel['refund_transaction_id']]
        report.check(original['direction']=='debit' and refund['direction']=='credit' and original['status']==refund['status']=='posted' and original['date']<=refund['date'], f'{rel["relationship_id"]}: require posted purchase then posted credit.')
        report.check(all(labels[r['transaction_id']]['merchant_id']==rel['merchant_id'] for r in [original,refund]), f'{rel["relationship_id"]}: merchant mismatch.')
        report.check((refund['paise']==original['paise'] if rel['refund_type']=='full' else 0<refund['paise']<original['paise']) and rel['refund_type'] in ('full','partial'), 'Refund type does not agree with amounts.')
        compare(refund['paise'],rel['refund_amount_paise'],'refund.refund_amount_paise',report)
        net = totals([original,refund])['net_posted_outflow']
        compare(net['amount_paise'],rel['expected_net_amount_paise'],'refund.expected_net_amount_paise',report)
        compare(net['amount_inr'],rel['expected_net_amount_inr'],'refund.expected_net_amount_inr',report)
    for overlap in gt['possible_service_overlaps']:
        report.check(overlap['status']=='requires_user_review' and overlap['proven_waste'] is False, 'Service overlap must remain a review candidate.')
    background = [labels[r['transaction_id']] for r in scenario['BACKGROUND']]
    report.check(len({l['merchant_id'] for l in background})==len(background) and all(l['recurring_group_id'] is None for l in background), 'Background merchants must occur once, without recurring labels.')
    actual = accounting(rows)
    actual['subscription_only'] = accounting([r for r in rows if labels[r['transaction_id']]['subscription_status']=='subscription'])
    compare(actual,gt['expected_posted_spending_totals'],'totals',report)
    excluded = sum(r['paise'] for r in rows if r['status']!='posted')
    print(f"  CSV totals: debit INR {actual['overall']['gross_posted_debits']['amount_inr']}; credit INR {actual['overall']['gross_posted_credits']['amount_inr']}; net INR {actual['overall']['net_posted_outflow']['amount_inr']}; excluded magnitudes INR {money(excluded)}")


def validate_invalid(directory, report):
    manifest = load_json(directory/'expected_errors.json')
    header, rows = read_csv(directory/manifest['fixture_file'])
    source_header, source = read_csv(directory/manifest['source_fixture'])
    report.check(source_header==COLUMNS and not field_errors(source_header,source), 'Manifest source fixture must have a valid schema and values.')
    report.check(header==source_header and len(rows)==len(source), 'Invalid fixture must retain source header and record count.')
    compare(len(rows),manifest['transaction_count'],'manifest.transaction_count',report)
    faults = manifest['expected_errors']
    compare(len(faults),manifest['fault_count'],'manifest.fault_count',report)
    report.check(len(faults)==14, 'Approved invalid fixture requires all 14 documented faults.')
    expected = Counter()
    changed = {}
    for fault in faults:
        n, field = fault['row_number'], fault['field']
        if not report.check(type(n) is int and 2<=n<=len(rows)+1 and field in COLUMNS, f'{fault["fault_id"]}: invalid record number or field.'):
            continue
        report.check(n not in changed, f'Record {n}: faults must be isolated, one per record.')
        changed[n] = field
        response = fault['expected_validation_response']
        report.check(response['severity']=='error' and response['action']=='reject_row', f'{fault["fault_id"]}: response must be error/reject_row.')
        expected[(n,field,response['code'])] += 1
        if n-2 < len(source):
            clean, invalid = source[n-2], rows[n-2]
            report.check(clean['transaction_id']==fault['source_transaction_id'] and clean[field]==fault['original_value'], f'{fault["fault_id"]}: original value/source ID disagrees with clean record {n}.')
            report.check(invalid.get(field)==fault['invalid_value'] and fault['invalid_value']!=fault['original_value'], f'{fault["fault_id"]}: documented bad value absent or unchanged.')
    approved_codes = Counter(['MISSING_TRANSACTION_ID','DUPLICATE_TRANSACTION_ID','INVALID_CALENDAR_DATE','INVALID_DATE_FORMAT','DATE_OUTSIDE_WINDOW','MISSING_DESCRIPTION','AMOUNT_NOT_POSITIVE','AMOUNT_NOT_POSITIVE','INVALID_AMOUNT','INVALID_AMOUNT_FORMAT','INVALID_AMOUNT_FORMAT','INVALID_CURRENCY','INVALID_DIRECTION','INVALID_STATUS'])
    report.check(Counter(f['expected_validation_response']['code'] for f in faults)==approved_codes, 'Manifest must cover the 14 approved fault types, including both nonpositive and amount-format cases.')
    for n,(clean,invalid) in enumerate(zip(source,rows),2):
        differences = {k for k in set(clean)|set(invalid) if clean.get(k)!=invalid.get(k)}
        wanted = {changed[n]} if n in changed else set()
        report.check(differences==wanted, f'Record {n}: changed fields {differences}; documented fields {wanted}. Restore undocumented changes.')
    actual_errors = field_errors(header,rows)
    actual = Counter((e['row_number'],e['field'],e['code']) for e in actual_errors)
    report.check(actual==expected, f'Invalid error mismatch: missing {list((expected-actual).elements())}; undocumented {list((actual-expected).elements())}.')
    policy = manifest['validation_policy']
    report.check(policy['collect_all_errors'] is True and policy['dataset_response']=='reject_dataset' and policy['compute_spending_totals'] is False and policy['auto_correct'] is False, 'Invalid policy must collect all errors, reject dataset, withhold totals, and disable repairs.')
    print(f'  Detected {len(actual_errors)} schema faults. Totals withheld; see pass/fail for manifest agreement.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--data-dir',type=Path,default=Path('.'),help='Directory containing transactions.csv and ground_truth.json')
    parser.add_argument('--fixtures-dir',type=Path,help='Override fixture root (default: DATA_DIR/fixtures)')
    parser.add_argument('--require-fixtures',action='store_true',help='Fail if the fixture suite is missing')
    args = parser.parse_args()
    tasks = [(args.data_dir,False)]
    fixtures = args.fixtures_dir or args.data_dir/'fixtures'
    if fixtures.exists() or args.require_fixtures or args.fixtures_dir is not None:
        tasks += [(fixtures/'clean',False),(fixtures/'messy',False),(fixtures/'invalid',True)]
    else:
        print('SKIP fixtures: directory absent; use --require-fixtures to make absence a failure.')
    reports = []
    for directory, invalid in tasks:
        report = Report(str(directory))
        try:
            (validate_invalid if invalid else validate_valid)(directory,report)
        except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError,csv.Error,ArithmeticError) as e:
            report.check(False,f'Cannot complete validation: {type(e).__name__}: {e}. Check the input path and JSON/CSV structure; no files were changed.')
        report.show()
        reports.append(report)
    failed = sum(bool(r.errors) for r in reports)
    print(f"{'FAIL' if failed else 'PASS'} overall: {len(reports)-failed}/{len(reports)} datasets passed.")
    return int(bool(failed))


if __name__=='__main__':
    raise SystemExit(main())

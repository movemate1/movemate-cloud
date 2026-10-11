#!/usr/bin/env python3
"""Deterministic, fictional INR transactions; Python 3.9+ standard library only.

Run: python generate_transactions.py --output-dir . --seed 42 --target-count 300
Also creates fixtures/{clean,messy,invalid}/transactions.csv, valid fixture
ground_truth.json files, and invalid/expected_errors.json. All bytes are validated
before writing. The approved observation window and scenario amounts are constants below.
Background merchants occur exactly once, preventing extra merchant recurring groups.
JSON uses integer paise and decimal INR strings; percentages use Decimal HALF_UP.
"""
import argparse
import calendar
import csv
import io
import json
import random
import re
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

START = date(2026, 1, 1)
END = date(2026, 6, 30)
COLUMNS = ['transaction_id', 'date', 'description', 'amount', 'currency', 'direction', 'status']
TOP_KEYS = ['schema_version', 'dataset_id', 'provenance', 'evaluation_policy',
            'canonical_merchants', 'transaction_labels', 'recurring_groups',
            'price_change_events', 'possible_service_overlaps', 'retry_relationships',
            'refund_relationships', 'expected_posted_spending_totals']


def money(paise):
    """Format signed integer paise without binary floating point."""
    sign = '-' if paise < 0 else ''
    return f'{sign}{abs(paise) // 100}.{abs(paise) % 100:02d}'


def months(start, end):
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        yield year, month
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)


def month_day(year, month, day):
    """Clamp requested billing day to month end, including leap-year February."""
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def accounting(rows):
    def total(subset):
        debit = sum(t['amount_paise'] for t in subset if t['status'] == 'posted' and t['direction'] == 'debit')
        credit = sum(t['amount_paise'] for t in subset if t['status'] == 'posted' and t['direction'] == 'credit')
        values = {'gross_posted_debits': debit, 'gross_posted_credits': credit,
                  'net_posted_outflow': debit - credit}
        return {k: {'amount_paise': v, 'amount_inr': money(v)} for k, v in values.items()}
    return {'currency': 'INR', 'overall': total(rows), 'monthly': [
        {'month': f'{y:04d}-{m:02d}', **total([t for t in rows if t['date'][:7] == f'{y:04d}-{m:02d}'])}
        for y, m in months(START, END)]}


def build(seed=42, target_count=300):
    # Separate generators: changing background size does not alter grocery amounts.
    grocery_rng = random.Random(seed)
    background_rng = random.Random(seed ^ 0xBACC)
    rows, labels, merchants, groups = [], {}, [], []
    merchant_by_name = {}

    def merchant(name, category, aliases=None):
        mid = f'MER{len(merchants) + 1:04d}'
        record = {'merchant_id': mid, 'canonical_name': name, 'category': category,
                  'aliases': aliases or [name.upper()], 'fictional': True}
        merchants.append(record)
        merchant_by_name[name] = record
        return mid

    def add(name, when, paise, scenario, subscription_status, findings=None,
            direction='debit', status='posted', description=None):
        tid = f'TXN{len(rows) + 1:06d}'
        record = merchant_by_name[name]
        rows.append({'transaction_id': tid, 'date': when.isoformat(),
                     'description': description or record['aliases'][0],
                     'amount_paise': paise, 'currency': 'INR',
                     'direction': direction, 'status': status})
        labels[tid] = {'transaction_id': tid, 'merchant_id': record['merchant_id'],
                       'scenario_id': scenario, 'subscription_status': subscription_status,
                       'recurring_group_id': None, 'expected_findings': findings or [],
                       'review_candidates': []}
        return tid

    defs = [
        ('StreamNest', 'video_streaming', ['STREAMNEST'], 'A', 5, 29900, True),
        ('NoteHarbor', 'notes', ['NOTEHARBOR', 'NOTEHARBOR.APP', 'NOTEHARBOR IN 8X4F2'], 'B', 10, 19900, True),
        ('CloudCrate', 'cloud_storage', ['CLOUDCRATE'], 'C', 15, 14900, True),
        ('PixelForge Store', 'retail', None, 'D', None, None, False),
        ('FreshBasket', 'groceries', None, 'E', None, None, False),
        ('Maple Court Housing', 'housing', None, 'F', 1, 1200000, False),
        ('ViewBloom', 'video_streaming', None, 'G', 7, 34900, True),
        ('TuneTrail', 'music_streaming', None, 'H', 20, 12900, True),
        ('FitOrbit', 'fitness', None, 'I', 25, 49900, True),
        ('LearnLoom', 'learning_purchase', None, 'J', None, None, None),
        ('TaskPebble', 'unknown', None, 'K', None, None, None),
        ('PendingCart', 'retail', None, 'L', None, None, None),
    ]
    for name, category, aliases, *_ in defs:
        merchant(name, category, aliases)
    retry, price, refunds, overlap = [], [], [], []
    duplicate_ids = []
    for name, _, _, scenario, day, base, subscription in defs:
        if day is None:
            continue
        gid = f'RG_{scenario}'
        successful, related = [], []
        for y, m in months(START, END):
            when = month_day(y, m, day)
            amount = 17900 if scenario == 'C' and m >= 4 else base
            if scenario == 'H' and m == 3:
                failed = add(name, when, amount, scenario, 'subscription', ['failed_payment'], status='failed')
                tid = add(name, when + timedelta(days=2), amount, scenario, 'subscription', ['successful_retry'])
                related.append(failed)
                retry.append({'relationship_id': 'RETRY_H_202603', 'merchant_id': merchant_by_name[name]['merchant_id'],
                              'failed_transaction_id': failed, 'retry_transaction_id': tid,
                              'expected_successful_payment_count': 1, 'posted_spending_paise': amount})
            else:
                tid = add(name, when, amount, scenario, 'subscription' if subscription else 'nonsubscription',
                          ['recurring_subscription' if subscription else 'recurring_housing_payment'],
                          description=merchant_by_name[name]['aliases'][(m - 1) % len(merchant_by_name[name]['aliases'])])
            successful.append(tid)
            if scenario == 'I' and m == 5:
                extra = add(name, when, amount, scenario, 'subscription', ['possible_duplicate_charge'])
                duplicate_ids = [tid, extra]
                related.append(extra)
        for tid in successful + related:
            labels[tid]['recurring_group_id'] = gid
        groups.append({'recurring_group_id': gid, 'merchant_id': merchant_by_name[name]['merchant_id'],
                       'recurrence_type': 'monthly', 'scheduled_day': day,
                       'subscription_status': 'subscription' if subscription else 'nonsubscription',
                       'successful_payment_transaction_ids': successful, 'related_transaction_ids': related,
                       'expected_successful_billing_cycles': 6,
                       'amount_pattern': 'sustained_step_increase' if scenario == 'C' else 'fixed',
                       'expected_finding': 'recurring_subscription' if subscription else 'recurring_housing_payment'})
        if scenario == 'C':
            pct = (Decimal(3000) / Decimal(14900) * 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            price.append({'event_id': 'PRICE_C_202604', 'recurring_group_id': gid,
                          'merchant_id': merchant_by_name[name]['merchant_id'],
                          'previous_amount_paise': 14900, 'new_amount_paise': 17900,
                          'increase_amount_paise': 3000, 'increase_percentage': str(pct),
                          'percentage_formula': '30 / 149 * 100', 'first_higher_charge_date': '2026-04-15',
                          'first_higher_transaction_id': successful[3],
                          'baseline_transaction_ids': successful[:3], 'higher_transaction_ids': successful[3:],
                          'finding_status': 'sustained_observed_increase', 'cause': 'unknown'})

    add('PixelForge Store', date(2026, 2, 12), 249900, 'D', 'nonsubscription', ['one_time_purchase'])
    grocery_ids = []
    when = START + timedelta(days=(5 - START.weekday()) % 7)
    while when <= END:
        grocery_ids.append(add('FreshBasket', when, grocery_rng.randint(85000, 145000), 'E',
                               'nonsubscription', ['regular_grocery_spending']))
        when += timedelta(days=7)
    for tid in grocery_ids:
        labels[tid]['recurring_group_id'] = 'RG_E'
    groups.append({'recurring_group_id': 'RG_E', 'merchant_id': merchant_by_name['FreshBasket']['merchant_id'],
                   'recurrence_type': 'weekly', 'scheduled_weekday': 'Saturday',
                   'subscription_status': 'nonsubscription',
                   'successful_payment_transaction_ids': grocery_ids, 'related_transaction_ids': [],
                   'expected_successful_billing_cycles': len(grocery_ids), 'amount_pattern': 'variable',
                   'amount_range_paise': [85000, 145000], 'expected_finding': 'regular_grocery_spending'})
    for month, debit_day, credit_day, credit_amount, kind in [(2, 8, 11, 79900, 'full'), (4, 8, 12, 30000, 'partial')]:
        debit = add('LearnLoom', date(2026, month, debit_day), 79900, 'J', 'unconfirmed', ['purchase_with_refund'])
        credit = add('LearnLoom', date(2026, month, credit_day), credit_amount, 'J', 'unconfirmed', ['refund'], direction='credit')
        refunds.append({'relationship_id': f'REFUND_J_{month:02d}',
                        'merchant_id': merchant_by_name['LearnLoom']['merchant_id'],
                        'original_transaction_id': debit, 'refund_transaction_id': credit,
                        'refund_type': kind, 'refund_amount_paise': credit_amount,
                        'expected_net_amount_paise': 79900 - credit_amount,
                        'expected_net_amount_inr': money(79900 - credit_amount)})
    add('TaskPebble', date(2026, 6, 18), 24900, 'K', 'unknown', ['insufficient_history'])
    add('PendingCart', END, 45900, 'L', 'unknown', ['excluded_from_posted_totals'], status='pending')
    for tid in duplicate_ids:
        labels[tid]['review_candidates'].append({'finding_id': 'DUP_I_202605', 'finding_type': 'possible_duplicate_charge',
                                                'status': 'requires_user_review', 'transaction_ids': duplicate_ids,
                                                'confirmed_error': False})
    overlap.append({'overlap_id': 'OVERLAP_AG', 'merchant_ids': [merchant_by_name[n]['merchant_id'] for n in ['StreamNest', 'ViewBloom']],
                    'recurring_group_ids': ['RG_A', 'RG_G'], 'service_category': 'video_streaming',
                    'status': 'requires_user_review', 'proven_waste': False,
                    'combined_monthly_posted_charges_paise': 64800,
                    'combined_monthly_posted_charges_inr': '648.00',
                    'months': [f'{y}-{m:02d}' for y, m in months(START, END)]})
    deliberate_count = len(rows)
    if target_count < deliberate_count:
        raise ValueError(f'target-count must be at least {deliberate_count} to retain all scenarios')
    # Every background purchase has a distinct canonical merchant, not merely a new alias.
    for i in range(target_count - deliberate_count):
        name = f'AmberVale Market {i + 1:04d}'
        merchant(name, 'one_time_background_retail')
        when = START + timedelta(days=background_rng.randrange((END - START).days + 1))
        add(name, when, background_rng.randint(5000, 350000), 'BACKGROUND', 'nonsubscription', ['one_time_background_purchase'])
    rows.sort(key=lambda t: (t['date'], t['transaction_id']))
    counts = dict(sorted(Counter(label['scenario_id'] for label in labels.values()).items()))
    subscription_rows = [t for t in rows if labels[t['transaction_id']]['subscription_status'] == 'subscription']
    gt = {
        'schema_version': '1.0.0', 'dataset_id': f'synthetic-inr-20260101-20260630-seed{seed}-n{target_count}',
        'provenance': {'synthetic': True, 'fictional_account_id': 'ACCOUNT_SYNTHETIC_001',
                       'observation_start': START.isoformat(), 'observation_end': END.isoformat(),
                       'seed': seed, 'target_transaction_count': target_count, 'actual_transaction_count': len(rows),
                       'deliberate_transaction_count': deliberate_count, 'scenario_counts': counts,
                       'generator': 'generate_transactions.py', 'generator_version': '1.1.0',
                       'external_apis': False, 'real_banking_data': False},
        'evaluation_policy': {'currency': 'INR', 'money_representation': 'integer paise internally and in JSON amount_paise fields; CSV and JSON amount_inr strings have two decimal places',
                              'money_rounding': 'none required: all amounts are generated in integer paise',
                              'percentage_rounding': 'Decimal ROUND_HALF_UP to two decimal places',
                              'posted_totals_rule': 'posted debit magnitudes minus posted credit magnitudes; failed and pending excluded; own transaction date determines month',
                              'subscription_totals_rule': 'separate totals over known subscription labels; includes both FitOrbit May posted debits',
                              'background_rule': 'one transaction per unique fictional canonical merchant; no additional merchant recurring groups',
                              'uncertainty_policy': 'overlaps and duplicate charges are review candidates; TaskPebble has insufficient history; LearnLoom subscription status is unconfirmed',
                              'not_established_by_transactions': ['usage', 'cancellation', 'account ownership', 'reason for a price increase', 'whether an overlapping service is unnecessary', 'whether a duplicate charge is an error'],
                              'accuracy_claim': 'Synthetic scenario coverage does not establish real-world accuracy.'},
        'canonical_merchants': merchants, 'transaction_labels': [labels[t['transaction_id']] for t in rows],
        'recurring_groups': groups, 'price_change_events': price, 'possible_service_overlaps': overlap,
        'retry_relationships': retry, 'refund_relationships': refunds,
        'expected_posted_spending_totals': {**accounting(rows), 'subscription_only': accounting(subscription_rows)},
    }
    return rows, gt


def csv_text(rows):
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=COLUMNS, lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({k: money(row['amount_paise']) if k == 'amount' else row[k] for k in COLUMNS})
    return output.getvalue()


def require(condition, message):
    if not condition:
        raise ValueError('Validation failed: ' + message)


def validate(rows, gt, exported, fixture_type='clean'):
    """Validate exported bytes in memory BEFORE writing either output file."""
    require(list(gt) == TOP_KEYS, 'ground truth top-level schema')
    ids = {t['transaction_id'] for t in rows}
    mids = {m['merchant_id'] for m in gt['canonical_merchants']}
    gids = {g['recurring_group_id'] for g in gt['recurring_groups']}
    require(len(ids) == len(rows), 'unique transaction IDs')
    require(rows == sorted(rows, key=lambda t: (t['date'], t['transaction_id'])), 'ordering')
    reader = csv.DictReader(io.StringIO(exported))
    require(reader.fieldnames == COLUMNS, 'exact CSV columns, without labels')
    decoded = list(reader)
    require(len(decoded) == len(rows), 'exported row count')
    for source, item in zip(rows, decoded):
        require(set(item) == set(COLUMNS), 'CSV schema')
        require(bool(re.fullmatch(r'TXN\d{6,}', item['transaction_id'])), 'ID format')
        d = date.fromisoformat(item['date'])
        require(d.isoformat() == item['date'] and START <= d <= END, 'date bounds and format')
        require(bool(item['description'].strip()), 'nonempty description')
        require(bool(re.fullmatch(r'\d+\.\d{2}', item['amount'])), 'amount format')
        whole, fraction = item['amount'].split('.')
        paise = int(whole) * 100 + int(fraction)
        require(paise > 0 and paise == source['amount_paise'], 'positive exact money')
        require(item['currency'] == 'INR' and item['direction'] in ('debit', 'credit') and item['status'] in ('posted', 'pending', 'failed'), 'enum values')
        item['amount_paise'] = paise
    require(accounting(decoded) == {k: v for k, v in gt['expected_posted_spending_totals'].items() if k != 'subscription_only'}, 'exported posted totals')
    labels = {t['transaction_id']: t for t in gt['transaction_labels']}
    require(len(labels) == len(rows) and set(labels) == ids, 'one label per transaction')
    subrows = [t for t in decoded if labels[t['transaction_id']]['subscription_status'] == 'subscription']
    require(accounting(subrows) == gt['expected_posted_spending_totals']['subscription_only'], 'subscription totals')
    def references(value):
        if isinstance(value, dict):
            for key, val in value.items():
                if key.endswith('transaction_id'):
                    require(val in ids, key + ' resolves')
                elif key.endswith('transaction_ids'):
                    require(all(x in ids for x in val), key + ' resolves')
                elif key == 'merchant_id':
                    require(val in mids, 'merchant resolves')
                elif key == 'merchant_ids':
                    require(all(x in mids for x in val), 'merchants resolve')
                elif key == 'recurring_group_id' and val is not None:
                    require(val in gids, 'group resolves')
                elif key == 'recurring_group_ids':
                    require(all(x in gids for x in val), 'groups resolve')
                references(val)
        elif isinstance(value, list):
            for val in value:
                references(val)
    references(gt)
    by_scenario = {s: [t for t in rows if labels[t['transaction_id']]['scenario_id'] == s] for s in list('ABCDEFGHIJKL') + ['BACKGROUND']}
    expected = {'A': 6, 'B': 6, 'C': 6, 'D': 1, 'E': 26, 'F': 6, 'G': 6, 'H': 7, 'I': 7, 'J': 4, 'K': 1, 'L': 1}
    require({s: len(by_scenario[s]) for s in expected} == expected, 'scenario counts')
    # Verify the entire deliberate schedule as tuples, independently of row order.
    def signature(t):
        return (t['date'], t['amount_paise'], t['direction'], t['status'])
    for scenario, day, amount in [('A', 5, 29900), ('B', 10, 19900), ('C', 15, 14900), ('F', 1, 1200000), ('G', 7, 34900), ('H', 20, 12900), ('I', 25, 49900)]:
        scheduled = []
        for m in range(1, 7):
            amt = 17900 if scenario == 'C' and m >= 4 else amount
            if scenario == 'H' and m == 3:
                scheduled += [('2026-03-20', amt, 'debit', 'failed'), ('2026-03-22', amt, 'debit', 'posted')]
            else:
                scheduled.append((date(2026, m, day).isoformat(), amt, 'debit', 'posted'))
            if scenario == 'I' and m == 5:
                scheduled.append(('2026-05-25', amt, 'debit', 'posted'))
        require(Counter(map(signature, by_scenario[scenario])) == Counter(scheduled), scenario + ' dates, amounts, and states')
    for s, scheduled in {
        'D': [('2026-02-12', 249900, 'debit', 'posted')],
        'J': [('2026-02-08', 79900, 'debit', 'posted'), ('2026-02-11', 79900, 'credit', 'posted'), ('2026-04-08', 79900, 'debit', 'posted'), ('2026-04-12', 30000, 'credit', 'posted')],
        'K': [('2026-06-18', 24900, 'debit', 'posted')],
        'L': [('2026-06-30', 45900, 'debit', 'pending')],
    }.items():
        require(Counter(map(signature, by_scenario[s])) == Counter(scheduled), s + ' fixed scenario')
    saturday_dates = {(START + timedelta(days=i)).isoformat() for i in range((END - START).days + 1) if (START + timedelta(days=i)).weekday() == 5}
    require({t['date'] for t in by_scenario['E']} == saturday_dates, 'every Saturday exactly once')
    require(all(85000 <= t['amount_paise'] <= 145000 and t['status'] == 'posted' and t['direction'] == 'debit' for t in by_scenario['E']), 'grocery amounts and status')
    if fixture_type == 'clean':
        require(len({t['description'] for t in by_scenario['B']}) == 3, 'merchant aliases')
    require(len({labels[t['transaction_id']]['merchant_id'] for t in by_scenario['B']}) == 1, 'alias canonicalization')
    background_mids = [labels[t['transaction_id']]['merchant_id'] for t in by_scenario['BACKGROUND']]
    require(len(background_mids) == len(set(background_mids)), 'no background merchant repeats')
    require(all(labels[t['transaction_id']]['recurring_group_id'] is None for t in by_scenario['BACKGROUND']), 'no background recurring labels')
    require(all(any(f['finding_type'] == 'possible_duplicate_charge' for f in labels[t['transaction_id']]['review_candidates']) for t in by_scenario['I'] if t['date'] == '2026-05-25'), 'duplicate review labels')
    require(len(rows) == gt['provenance']['target_transaction_count'], 'target count')


def strict_csv_errors(content):
    """Reference validation contract: collect field errors; reject on any error.

    row_number is the 1-based logical CSV record index INCLUDING the header.
    Each invalid row has only one injected field fault. No monetary totals should
    be accepted for the invalid dataset, even if other rows are individually valid.
    """
    errors = []
    def error(row, field, code):
        errors.append({'row_number': row, 'field': field, 'code': code})
    reader = csv.DictReader(io.StringIO(content, newline=''))
    if reader.fieldnames != COLUMNS:
        return [{'row_number': 1, 'field': 'header', 'code': 'INVALID_SCHEMA'}]
    seen = set()
    for number, row in enumerate(reader, 2):
        if None in row or any(v is None for v in row.values()):
            error(number, 'row', 'INVALID_COLUMN_COUNT')
            continue
        tid = row['transaction_id']
        if not tid.strip():
            error(number, 'transaction_id', 'MISSING_TRANSACTION_ID')
        elif tid in seen:
            error(number, 'transaction_id', 'DUPLICATE_TRANSACTION_ID')
        else:
            seen.add(tid)
        raw_date = row['date']
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw_date):
            error(number, 'date', 'INVALID_DATE_FORMAT')
        else:
            try:
                parsed = date.fromisoformat(raw_date)
            except ValueError:
                error(number, 'date', 'INVALID_CALENDAR_DATE')
            else:
                if not START <= parsed <= END:
                    error(number, 'date', 'DATE_OUTSIDE_WINDOW')
        if not row['description'].strip():
            error(number, 'description', 'MISSING_DESCRIPTION')
        raw_amount = row['amount']
        # Precedence avoids cascading errors for one amount fault.
        if not re.fullmatch(r'-?\d+(?:\.\d+)?', raw_amount):
            error(number, 'amount', 'INVALID_AMOUNT')
        elif Decimal(raw_amount) <= 0:
            error(number, 'amount', 'AMOUNT_NOT_POSITIVE')
        elif not re.fullmatch(r'\d+\.\d{2}', raw_amount):
            error(number, 'amount', 'INVALID_AMOUNT_FORMAT')
        for field, valid, code in [
                ('currency', ('INR',), 'INVALID_CURRENCY'),
                ('direction', ('debit', 'credit'), 'INVALID_DIRECTION'),
                ('status', ('posted', 'pending', 'failed'), 'INVALID_STATUS')]:
            if row[field] not in valid:
                error(number, field, code)
    return errors


def encode_csv_records(records):
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=COLUMNS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)
    return output.getvalue()


def make_fixtures(rows, gt):
    """Return validated fixture bytes without writing anything yet."""
    import copy
    clean_text = csv_text(rows)
    clean_gt = copy.deepcopy(gt)
    clean_gt['provenance']['fixture_type'] = 'clean'
    clean_gt['provenance']['generator_version'] = '1.1.0'
    messy_rows, messy_gt = copy.deepcopy(rows), copy.deepcopy(clean_gt)
    messy_gt['dataset_id'] += '-messy'
    messy_gt['provenance']['fixture_type'] = 'messy'
    messy_gt['provenance']['source_dataset_id'] = gt['dataset_id']
    messy_gt['evaluation_policy']['messy_description_policy'] = (
        'Preserve raw descriptions; exact aliases including casing, whitespace, '
        'punctuation, Unicode, and transaction reference suffixes map to merchant_id.')
    labels = {t['transaction_id']: t for t in messy_gt['transaction_labels']}
    merchants = {m['merchant_id']: m for m in messy_gt['canonical_merchants']}
    for i, row in enumerate(messy_rows):
        base = row['description']
        # Rotate deterministically: no dependence on a shared random stream.
        variant = i % 6
        variants = [base.lower(), f'  {base}  ', f'{base}.IN REF {row["transaction_id"]}',
                    f'{base}, "ONLINE"', f'{base} • INDIA', f'PAY*{base}  {row["transaction_id"]}']
        row['description'] = variants[variant]
        m = merchants[labels[row['transaction_id']]['merchant_id']]
        if row['description'] not in m['aliases']:
            m['aliases'].append(row['description'])
    messy_text = csv_text(messy_rows)
    validate(rows, clean_gt, clean_text)
    validate(messy_rows, messy_gt, messy_text, fixture_type='messy')
    for fixture_rows, fixture_gt in [(rows, clean_gt), (messy_rows, messy_gt)]:
        lm = {t['transaction_id']: t['merchant_id'] for t in fixture_gt['transaction_labels']}
        mm = {m['merchant_id']: set(m['aliases']) for m in fixture_gt['canonical_merchants']}
        alias_owner = {}
        for mid, aliases in mm.items():
            for alias in aliases:
                require(alias not in alias_owner or alias_owner[alias] == mid, 'unambiguous merchant alias')
                alias_owner[alias] = mid
        require(all(t['description'] in mm[lm[t['transaction_id']]] for t in fixture_rows), 'all raw descriptions resolve to correct merchant')
    require(not strict_csv_errors(clean_text), 'clean schema validation')
    require(not strict_csv_errors(messy_text), 'messy schema validation')
    records = list(csv.DictReader(io.StringIO(clean_text)))
    faults = [
        ('transaction_id', '', 'MISSING_TRANSACTION_ID', 'Transaction identifier is empty.'),
        ('transaction_id', records[0]['transaction_id'], 'DUPLICATE_TRANSACTION_ID', 'Identifier duplicates an earlier unchanged record.'),
        ('date', '2026-02-30', 'INVALID_CALENDAR_DATE', 'February 30 is not a calendar date.'),
        ('date', '15/03/2026', 'INVALID_DATE_FORMAT', 'Date must use YYYY-MM-DD.'),
        ('date', '2026-07-01', 'DATE_OUTSIDE_WINDOW', 'Valid date falls outside January–June 2026.'),
        ('description', '', 'MISSING_DESCRIPTION', 'Merchant description is empty.'),
        ('amount', '0.00', 'AMOUNT_NOT_POSITIVE', 'Zero is not a positive magnitude.'),
        ('amount', '-129.00', 'AMOUNT_NOT_POSITIVE', 'Negative magnitude violates direction-based accounting.'),
        ('amount', 'not-money', 'INVALID_AMOUNT', 'Amount is not numeric.'),
        ('amount', '199.001', 'INVALID_AMOUNT_FORMAT', 'Amount has more than two decimal places.'),
        ('amount', '299', 'INVALID_AMOUNT_FORMAT', 'Amount must include two decimal places.'),
        ('currency', 'USD', 'INVALID_CURRENCY', 'Dataset currency must be INR.'),
        ('direction', 'withdrawal', 'INVALID_DIRECTION', 'Direction must be debit or credit.'),
        ('status', 'settled', 'INVALID_STATUS', 'Status must be posted, pending, or failed.'),
    ]
    expected = []
    for index, (field, bad, code, explanation) in enumerate(faults, 1):
        original = records[index].copy()
        records[index][field] = bad
        require(sum(records[index][k] != original[k] for k in COLUMNS) == 1, 'exactly one field fault per row')
        expected.append({'fault_id': f'FAULT{index:03d}', 'row_number': index + 2,
                         'source_transaction_id': original['transaction_id'], 'field': field,
                         'original_value': original[field], 'invalid_value': bad,
                         'explanation': explanation,
                         'expected_validation_response': {'code': code, 'severity': 'error',
                                                          'action': 'reject_row'}})
    invalid_text = encode_csv_records(records)
    actual = strict_csv_errors(invalid_text)
    expected_signatures = [{'row_number': f['row_number'], 'field': f['field'],
                            'code': f['expected_validation_response']['code']} for f in expected]
    require(actual == expected_signatures, 'invalid fixture has exactly the documented errors')
    manifest = {'schema_version': '1.0.0', 'synthetic': True, 'fixture_file': 'transactions.csv',
                'source_dataset_id': gt['dataset_id'], 'seed': gt['provenance']['seed'],
                'source_fixture': '../clean/transactions.csv',
                'row_number_convention': '1-based logical CSV record number; header is record 1',
                'transaction_count': len(records), 'fault_count': len(expected),
                'isolation_policy': 'One altered field per affected row; remaining rows and header unchanged. Identifier faults are located by row_number and source_transaction_id.',
                'validation_policy': {'collect_all_errors': True, 'dataset_response': 'reject_dataset',
                                      'compute_spending_totals': False, 'auto_correct': False,
                                      'scope': 'strict schema and observation-window validation; merchant interpretation is not a validation error',
                                      'amount_error_precedence': ['INVALID_AMOUNT', 'AMOUNT_NOT_POSITIVE', 'INVALID_AMOUNT_FORMAT']},
                'expected_errors': expected}
    def encoded(obj):
        return (json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')
    return {'fixtures/clean/transactions.csv': clean_text.encode('utf-8'),
            'fixtures/clean/ground_truth.json': encoded(clean_gt),
            'fixtures/messy/transactions.csv': messy_text.encode('utf-8'),
            'fixtures/messy/ground_truth.json': encoded(messy_gt),
            'fixtures/invalid/transactions.csv': invalid_text.encode('utf-8'),
            'fixtures/invalid/expected_errors.json': encoded(manifest)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--target-count', type=int, default=300)
    parser.add_argument('--output-dir', type=Path, default=Path('.'))
    args = parser.parse_args()
    rows, gt = build(args.seed, args.target_count)
    exported = csv_text(rows)
    validate(rows, gt, exported)
    truth_text = json.dumps(gt, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    fixture_files = make_fixtures(rows, gt)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    # Binary writes keep exact UTF-8/LF bytes stable across operating systems.
    (args.output_dir / 'transactions.csv').write_bytes(exported.encode('utf-8'))
    (args.output_dir / 'ground_truth.json').write_bytes(truth_text.encode('utf-8'))
    for relative_path, content in fixture_files.items():
        destination = args.output_dir / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
    print(f'Validated and generated {len(rows)} transactions per fixture; 14 isolated invalid faults.')
    print('Scenario counts: ' + json.dumps(gt['provenance']['scenario_counts'], sort_keys=True))
    for key, value in gt['expected_posted_spending_totals']['overall'].items():
        print(f'{key}: INR {value["amount_inr"]}')


if __name__ == '__main__':
    main()

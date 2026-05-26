"""
Management command: python manage.py seed_demo

Creates a demo tenant, analyst user, and realistic sample data
so the app is usable immediately after deployment.

Usage:
    python manage.py seed_demo
    python manage.py seed_demo --reset   # wipe and re-seed
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils.text import slugify
from decimal import Decimal
from datetime import date
import random

from tenants.models import Tenant, TenantUser
from ingestion.models import DataSource, IngestionRun
from activity.models import ActivityRow


class Command(BaseCommand):
    help = 'Seed demo data for the Breathe ESG prototype'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Delete existing demo data first')

    def handle(self, *args, **options):
        if options['reset']:
            Tenant.objects.filter(slug='acme-corp').delete()
            User.objects.filter(username='analyst').delete()
            self.stdout.write('Cleared existing demo data.')

        # Create tenant
        tenant, _ = Tenant.objects.get_or_create(
            slug='acme-corp',
            defaults={'name': 'Acme Manufacturing Ltd', 'industry': 'Manufacturing'}
        )
        self.stdout.write(f'Tenant: {tenant.name}')

        # Create analyst user
        user, created = User.objects.get_or_create(
            username='analyst',
            defaults={'email': 'analyst@acmecorp.com', 'first_name': 'Priya', 'last_name': 'Sharma'}
        )
        if created:
            user.set_password('demo1234')
            user.save()

        TenantUser.objects.get_or_create(
            user=user, defaults={'tenant': tenant, 'role': 'ANALYST'}
        )
        self.stdout.write(f'User: analyst / demo1234')

        # Create data sources
        sap_source, _ = DataSource.objects.get_or_create(
            tenant=tenant, source_type='SAP', name='Berlin Plant SAP Export'
        )
        util_source, _ = DataSource.objects.get_or_create(
            tenant=tenant, source_type='UTILITY', name='UK Facilities Electricity'
        )
        travel_source, _ = DataSource.objects.get_or_create(
            tenant=tenant, source_type='TRAVEL', name='Concur Travel Q1 2024'
        )

        # Create ingestion runs
        sap_run, _ = IngestionRun.objects.get_or_create(
            data_source=sap_source,
            defaults={
                'status': 'COMPLETED', 'original_filename': 'sap_migo_export_q1.csv',
                'row_count': 12, 'error_count': 0
            }
        )
        util_run, _ = IngestionRun.objects.get_or_create(
            data_source=util_source,
            defaults={
                'status': 'COMPLETED', 'original_filename': 'utility_bills_q1.csv',
                'row_count': 9, 'error_count': 0
            }
        )
        travel_run, _ = IngestionRun.objects.get_or_create(
            data_source=travel_source,
            defaults={
                'status': 'COMPLETED', 'original_filename': 'concur_sae_q1_2024.csv',
                'row_count': 15, 'error_count': 0
            }
        )

        # SAP fuel rows
        sap_rows = [
            ('2024-01-08', '2024-01-08', Decimal('1500'), 'L', Decimal('3808.5'), Decimal('2.5390'), 'Diesel — Berlin Hauptwerk', 'Berlin Hauptwerk', 'SAP_4900001234_0', 'PENDING'),
            ('2024-01-15', '2024-01-15', Decimal('800'),  'L', Decimal('2031.2'), Decimal('2.5390'), 'Diesel — Berlin Hauptwerk', 'Berlin Hauptwerk', 'SAP_4900001235_1', 'APPROVED'),
            ('2024-01-22', '2024-01-22', Decimal('2100'), 'L', Decimal('5331.9'), Decimal('2.5390'), 'Gasoil — Hamburg Lager',    'Hamburg Lager',    'SAP_4900001236_2', 'PENDING'),
            ('2024-02-05', '2024-02-05', Decimal('950'),  'L', Decimal('2412.1'), Decimal('2.5390'), 'Diesel — Berlin Hauptwerk', 'Berlin Hauptwerk', 'SAP_4900001237_3', 'FLAGGED'),
            ('2024-02-12', '2024-02-12', Decimal('300'),  'm3', Decimal('612.9'), Decimal('2.0430'), 'Natural Gas — München Produktion', 'München Produktion', 'SAP_4900001238_4', 'PENDING'),
            ('2024-02-19', '2024-02-19', Decimal('1800'), 'L', Decimal('4570.2'), Decimal('2.5390'), 'Diesel — Berlin Hauptwerk', 'Berlin Hauptwerk', 'SAP_4900001239_5', 'APPROVED'),
            ('2024-03-04', '2024-03-04', Decimal('1200'), 'L', Decimal('3046.8'), Decimal('2.5390'), 'Petrol — Berlin Hauptwerk', 'Berlin Hauptwerk', 'SAP_4900001240_6', 'PENDING'),
            ('2024-03-11', '2024-03-11', Decimal('650'),  'm3', Decimal('1327.95'), Decimal('2.0430'), 'Natural Gas — Hamburg Lager', 'Hamburg Lager', 'SAP_4900001241_7', 'PENDING'),
            ('2024-03-18', '2024-03-18', Decimal('2400'), 'L', Decimal('6093.6'), Decimal('2.5390'), 'Diesel — Berlin Hauptwerk', 'Berlin Hauptwerk', 'SAP_4900001242_8', 'APPROVED'),
            ('2024-03-25', '2024-03-25', Decimal('500'),  'L', Decimal('777.5'),  Decimal('1.5550'), 'LPG — München Produktion',  'München Produktion', 'SAP_4900001243_9', 'PENDING'),
        ]

        for ps, pe, av, au, co2e, ef, desc, loc, src_id, stat in sap_rows:
            row, created = ActivityRow.objects.get_or_create(
                tenant=tenant, source_type='SAP', source_row_id=src_id,
                defaults={
                    'ingestion_run': sap_run, 'scope': 1, 'category': 'fuel_combustion',
                    'activity_value': av, 'activity_unit': au, 'co2e_kg': co2e,
                    'emission_factor': ef, 'emission_factor_source': 'DEFRA_2023',
                    'period_start': date.fromisoformat(ps), 'period_end': date.fromisoformat(pe),
                    'raw_data': {'BUDAT': ps.replace('-', ''), 'MENGE': str(av), 'MEINS': au, 'MAKTX': desc},
                    'description': desc, 'location': loc, 'status': stat,
                    'flagged_reason': 'Quantity unusually high vs prior month — please verify plant records.' if stat == 'FLAGGED' else '',
                }
            )

        # Utility rows (prorated billing periods)
        util_rows = [
            ('2024-01-01', '2024-01-31', Decimal('18500'), Decimal('3866.5'),  Decimal('0.2090'), 'Electricity — London HQ', 'London HQ', 'UTIL_ACC001_2024-01-01_2024-01-01', 'PENDING'),
            ('2024-02-01', '2024-02-29', Decimal('17200'), Decimal('3594.8'),  Decimal('0.2090'), 'Electricity — London HQ', 'London HQ', 'UTIL_ACC001_2024-02-01_2024-02-01', 'APPROVED'),
            ('2024-03-01', '2024-03-31', Decimal('16800'), Decimal('3511.2'),  Decimal('0.2090'), 'Electricity — London HQ', 'London HQ', 'UTIL_ACC001_2024-03-01_2024-03-01', 'PENDING'),
            ('2024-01-01', '2024-01-31', Decimal('9200'),  Decimal('1922.8'),  Decimal('0.2090'), 'Electricity — Manchester Depot', 'Manchester Depot', 'UTIL_ACC002_2024-01-01_2024-01-01', 'APPROVED'),
            ('2024-02-01', '2024-02-29', Decimal('8700'),  Decimal('1818.3'),  Decimal('0.2090'), 'Electricity — Manchester Depot (prorated from 2024-01-15 to 2024-02-14)', 'Manchester Depot', 'UTIL_ACC002_2024-02-01_2024-02-01', 'PENDING'),
            ('2024-03-01', '2024-03-31', Decimal('9500'),  Decimal('1985.5'),  Decimal('0.2090'), 'Electricity — Manchester Depot', 'Manchester Depot', 'UTIL_ACC002_2024-03-01_2024-03-01', 'FLAGGED'),
            ('2024-01-01', '2024-01-31', Decimal('5400'),  Decimal('1128.6'),  Decimal('0.2090'), 'Electricity — Edinburgh Office', 'Edinburgh Office', 'UTIL_ACC003_2024-01-01_2024-01-01', 'PENDING'),
            ('2024-02-01', '2024-02-29', Decimal('4900'),  Decimal('1024.1'),  Decimal('0.2090'), 'Electricity — Edinburgh Office', 'Edinburgh Office', 'UTIL_ACC003_2024-02-01_2024-02-01', 'PENDING'),
            ('2024-03-01', '2024-03-31', Decimal('5100'),  Decimal('1065.9'),  Decimal('0.2090'), 'Electricity — Edinburgh Office', 'Edinburgh Office', 'UTIL_ACC003_2024-03-01_2024-03-01', 'APPROVED'),
        ]

        for ps, pe, av, co2e, ef, desc, loc, src_id, stat in util_rows:
            ActivityRow.objects.get_or_create(
                tenant=tenant, source_type='UTILITY', source_row_id=src_id,
                defaults={
                    'ingestion_run': util_run, 'scope': 2, 'category': 'purchased_electricity',
                    'activity_value': av, 'activity_unit': 'kWh', 'co2e_kg': co2e,
                    'emission_factor': ef, 'emission_factor_source': 'DEFRA_2023',
                    'period_start': date.fromisoformat(ps), 'period_end': date.fromisoformat(pe),
                    'raw_data': {'ACCOUNT_NUMBER': src_id.split('_')[1], 'CONSUMPTION_KWH': str(av), 'START_DATE': ps, 'END_DATE': pe},
                    'description': desc, 'location': loc, 'status': stat,
                    'flagged_reason': 'Spike vs prior month — verify meter reading multiplier' if stat == 'FLAGGED' else '',
                }
            )

        # Travel rows
        travel_rows = [
            ('2024-01-10', Decimal('5572'), 'km', Decimal('1086.5'), Decimal('0.1950'), 'business_travel_air', 'Flight LHR → JFK (Economy)', 'LHR → JFK', 'TRAVEL_EXP2024001_0', 'APPROVED'),
            ('2024-01-15', Decimal('900'),  'km', Decimal('229.5'),  Decimal('0.2550'), 'business_travel_air', 'Flight LHR → CDG (Economy)', 'LHR → CDG', 'TRAVEL_EXP2024002_1', 'PENDING'),
            ('2024-01-15', Decimal('3'),    'nights', Decimal('62.4'),  Decimal('20.8'), 'business_travel_hotel', 'Hotel stay — Paris (3 nights)', 'Paris', 'TRAVEL_EXP2024002_2', 'PENDING'),
            ('2024-01-22', Decimal('9583'), 'km', Decimal('3546.7'), Decimal('0.3700'), 'business_travel_air', 'Flight LHR → BOM (Business)', 'LHR → BOM', 'TRAVEL_EXP2024003_3', 'FLAGGED'),
            ('2024-01-22', Decimal('5'),    'nights', Decimal('104.0'), Decimal('20.8'), 'business_travel_hotel', 'Hotel stay — Mumbai (5 nights)', 'Mumbai', 'TRAVEL_EXP2024003_4', 'PENDING'),
            ('2024-02-05', Decimal('6738'), 'km', Decimal('1313.9'), Decimal('0.1950'), 'business_travel_air', 'Flight LHR → JFK (Economy)', 'LHR → JFK', 'TRAVEL_EXP2024004_5', 'APPROVED'),
            ('2024-02-05', Decimal('4'),    'nights', Decimal('83.2'),  Decimal('20.8'), 'business_travel_hotel', 'Hotel stay — New York (4 nights)', 'New York', 'TRAVEL_EXP2024004_6', 'APPROVED'),
            ('2024-02-12', Decimal('480'),  'km', Decimal('80.6'),   Decimal('0.1680'), 'business_travel_car', 'Car rental — Edinburgh', 'Edinburgh', 'TRAVEL_EXP2024005_7', 'PENDING'),
            ('2024-02-19', Decimal('1105'), 'km', Decimal('281.8'),  Decimal('0.2550'), 'business_travel_air', 'Flight LHR → AMS (Economy)', 'LHR → AMS', 'TRAVEL_EXP2024005_8', 'PENDING'),
            ('2024-03-04', Decimal('5572'), 'km', Decimal('1086.5'), Decimal('0.1950'), 'business_travel_air', 'Flight LHR → JFK (Economy)', 'LHR → JFK', 'TRAVEL_EXP2024006_9', 'PENDING'),
            ('2024-03-11', Decimal('341'),  'km', Decimal('57.3'),   Decimal('0.1680'), 'business_travel_car', 'Car rental — Manchester', 'Manchester', 'TRAVEL_EXP2024007_10', 'APPROVED'),
            ('2024-03-18', Decimal('9583'), 'km', Decimal('1869.2'), Decimal('0.1950'), 'business_travel_air', 'Flight LHR → BOM (Economy)', 'LHR → BOM', 'TRAVEL_EXP2024008_11', 'PENDING'),
        ]

        for txn_date, av, au, co2e, ef, cat, desc, loc, src_id, stat in travel_rows:
            ActivityRow.objects.get_or_create(
                tenant=tenant, source_type='TRAVEL', source_row_id=src_id,
                defaults={
                    'ingestion_run': travel_run, 'scope': 3, 'category': cat,
                    'activity_value': av, 'activity_unit': au, 'co2e_kg': co2e,
                    'emission_factor': ef, 'emission_factor_source': 'DEFRA_2023',
                    'period_start': date.fromisoformat(txn_date), 'period_end': date.fromisoformat(txn_date),
                    'raw_data': {'EXPENSE_TYPE': cat.split('_')[-1].upper(), 'TRANSACTION_DATE': txn_date, 'DISTANCE': str(av), 'DISTANCE_UNIT': au.upper()},
                    'description': desc, 'location': loc, 'status': stat,
                    'flagged_reason': 'Business class ticket — confirm approval from line manager per travel policy.' if stat == 'FLAGGED' else '',
                }
            )

        total = ActivityRow.objects.filter(tenant=tenant).count()
        self.stdout.write(self.style.SUCCESS(f'\n✓ Demo seeded: {total} activity rows'))
        self.stdout.write('Login: analyst / demo1234')

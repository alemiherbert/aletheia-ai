"""
Management command to load PARC rules from JSON files into the database.
"""
import json
import os
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings
from rules.models import PARCRule


class Command(BaseCommand):
    help = 'Load PARC compliance rules from JSON files into the database'

    def add_arguments(self, parser):
        parser.add_argument(
            '--parc-version',
            type=str,
            default='2023',
            help='PARC version to load (default: 2023)'
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing rules before loading'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be loaded without actually loading'
        )

    def handle(self, *args, **options):
        parc_version = options['parc_version']
        clear = options['clear']
        dry_run = options['dry_run']

        # Construct path to PARC rules directory
        base_dir = Path(settings.BASE_DIR).parent
        parc_rules_dir = base_dir / 'backend_django' / 'parc_rules' / parc_version

        if not parc_rules_dir.exists():
            raise CommandError(f'PARC rules directory not found: {parc_rules_dir}')

        self.stdout.write(f'Loading PARC {parc_version} rules from: {parc_rules_dir}')

        # Clear existing rules if requested
        if clear and not dry_run:
            deleted_count = PARCRule.objects.filter(parc_version=parc_version).delete()[0]
            self.stdout.write(
                self.style.WARNING(f'Deleted {deleted_count} existing rules for version {parc_version}')
            )

        # Find all JSON batch files
        json_files = sorted(parc_rules_dir.glob('batch*.json'))
        
        if not json_files:
            raise CommandError(f'No batch*.json files found in {parc_rules_dir}')

        self.stdout.write(f'Found {len(json_files)} batch files')

        total_rules = 0
        created_count = 0
        updated_count = 0
        skipped_count = 0

        for json_file in json_files:
            self.stdout.write(f'\nProcessing {json_file.name}...')
            
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    rules_data = json.load(f)
                
                if not isinstance(rules_data, list):
                    self.stdout.write(
                        self.style.ERROR(f'Invalid format in {json_file.name}: expected list')
                    )
                    continue

                for rule_data in rules_data:
                    total_rules += 1
                    
                    # Extract rule fields
                    rule_id = rule_data.get('id')
                    if not rule_id:
                        self.stdout.write(
                            self.style.WARNING(f'Skipping rule without ID in {json_file.name}')
                        )
                        skipped_count += 1
                        continue

                    # Map JSON fields to model fields
                    rule_obj = {
                        'rule_id': rule_id,
                        'section': rule_data.get('parc_section', ''),
                        'title': rule_data.get('requirement_text', '')[:255],  # Truncate to fit CharField
                        'description': rule_data.get('requirement_text', ''),
                        'requirements': {
                            'requirement_type': rule_data.get('requirement_type', ''),
                            'validation_method': rule_data.get('validation_method', ''),
                            'example_pass': rule_data.get('example_pass', ''),
                            'example_fail': rule_data.get('example_fail', ''),
                            'source_reference': rule_data.get('source_reference', ''),
                        },
                        'priority': self._map_criticality_to_priority(rule_data.get('criticality', 'minor')),
                        'is_active': True,
                        'parc_version': rule_data.get('parc_version', parc_version),
                    }

                    if dry_run:
                        self.stdout.write(f'  [DRY RUN] Would process: {rule_id}')
                        continue

                    # Create or update the rule
                    try:
                        existing_rule = PARCRule.objects.filter(rule_id=rule_id).first()
                        
                        if existing_rule:
                            # Update existing rule
                            for key, value in rule_obj.items():
                                setattr(existing_rule, key, value)
                            existing_rule.save()
                            updated_count += 1
                            self.stdout.write(f'  ✓ Updated: {rule_id}')
                        else:
                            # Create new rule
                            PARCRule.objects.create(**rule_obj)
                            created_count += 1
                            self.stdout.write(f'  ✓ Created: {rule_id}')
                    
                    except Exception as e:
                        self.stdout.write(
                            self.style.ERROR(f'  ✗ Error processing {rule_id}: {str(e)}')
                        )
                        skipped_count += 1

            except json.JSONDecodeError as e:
                self.stdout.write(
                    self.style.ERROR(f'Failed to parse {json_file.name}: {str(e)}')
                )
                continue
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error processing {json_file.name}: {str(e)}')
                )
                continue

        # Summary
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write(self.style.SUCCESS('SUMMARY'))
        self.stdout.write('=' * 60)
        self.stdout.write(f'Total rules processed: {total_rules}')
        
        if dry_run:
            self.stdout.write(self.style.WARNING('[DRY RUN - No changes made]'))
        else:
            self.stdout.write(self.style.SUCCESS(f'Created: {created_count}'))
            self.stdout.write(self.style.SUCCESS(f'Updated: {updated_count}'))
            if skipped_count > 0:
                self.stdout.write(self.style.WARNING(f'Skipped: {skipped_count}'))

        self.stdout.write('=' * 60)

    def _map_criticality_to_priority(self, criticality: str) -> int:
        """Map criticality level to numeric priority."""
        criticality_map = {
            'critical': 15,
            'major': 10,
            'minor': 5,
        }
        return criticality_map.get(criticality.lower(), 5)

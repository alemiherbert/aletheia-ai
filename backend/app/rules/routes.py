"""
PARC rules management routes for administrators.
"""
import json
import os
from flask import request, jsonify, current_app
from flask_jwt_extended import jwt_required
from datetime import datetime, timezone
from typing import Dict, List, Any

from . import rules_bp
from ..models import UserRole
from ..utils.decorators import require_admin, log_activity, validate_json
from ..utils.validators import validate_parc_section
from ..compliance.analyzer import ParcComplianceAnalyzer


@rules_bp.route('/<parc_version>', methods=['GET'])
@jwt_required()
def get_rules(parc_version):
    """
    Get all PARC rules for a specific version.
    
    Query parameters:
    - category (str): Filter by rule category/tag
    - criticality (str): Filter by criticality level
    - search (str): Search in rule text or ID
    """
    try:
        # Get query parameters
        category = request.args.get('category')
        criticality = request.args.get('criticality')
        search_query = request.args.get('search', '').strip()
        
        # Load rules using the analyzer
        analyzer = ParcComplianceAnalyzer(parc_version)
        rules = analyzer.get_rules(category=category, criticality=criticality)
        
        # Apply text search if provided
        if search_query:
            search_lower = search_query.lower()
            rules = [
                rule for rule in rules
                if (search_lower in rule.get('id', '').lower() or
                    search_lower in rule.get('requirement_text', '').lower() or
                    search_lower in str(rule.get('tags', [])).lower())
            ]
        
        # Sort rules by ID for consistent ordering
        rules.sort(key=lambda x: x.get('id', ''))
        
        return jsonify({
            'parc_version': parc_version,
            'rules': rules,
            'total_rules': len(rules),
            'filters': {
                'category': category,
                'criticality': criticality,
                'search': search_query
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"Get rules error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch rules',
            'message': str(e)
        }), 500


@rules_bp.route('/<parc_version>/<rule_id>', methods=['GET'])
@jwt_required()
def get_rule_detail(parc_version, rule_id):
    """Get detailed information about a specific PARC rule."""
    try:
        analyzer = ParcComplianceAnalyzer(parc_version)
        rules = analyzer.get_rules()
        
        # Find the specific rule
        rule = next((r for r in rules if r['id'] == rule_id), None)
        
        if not rule:
            return jsonify({
                'error': 'Rule not found'
            }), 404
        
        return jsonify({
            'rule': rule
        })
        
    except Exception as e:
        current_app.logger.error(f"Get rule detail error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch rule details'
        }), 500


@rules_bp.route('/<parc_version>', methods=['POST'])
@jwt_required()
@require_admin
@validate_json('id', 'parc_section', 'requirement_text', 'requirement_type', 'criticality', 'weight')
@log_activity('create_rule', 'rule')
def create_rule(parc_version):
    """
    Create a new PARC rule (Admin only).
    
    Expected JSON payload:
    {
        "id": "PARC-COMP-XXX",
        "parc_section": "2.1.5",
        "requirement_text": "Rule description...",
        "requirement_type": "content_validation",
        "criticality": "critical",
        "weight": 10,
        "validation_method": "nlp semantic extraction",
        "example_pass": "Example of compliance...",
        "example_fail": "Example of non-compliance...",
        "tags": ["CompetentPerson", "Qualification"],
        "source_reference": "PARC.pdf section 2.1.5"
    }
    """
    try:
        data = request.get_json()
        
        # Validate rule ID format
        rule_id = data['id'].strip().upper()
        if not rule_id.startswith('PARC-'):
            return jsonify({
                'error': 'Rule ID must start with PARC-'
            }), 400
        
        # Validate PARC section format
        parc_section = data['parc_section'].strip()
        if not validate_parc_section(parc_section):
            return jsonify({
                'error': 'Invalid PARC section format (should be like "2.1" or "2.1.5")'
            }), 400
        
        # Validate criticality
        valid_criticalities = ['critical', 'major', 'minor']
        criticality = data['criticality'].lower()
        if criticality not in valid_criticalities:
            return jsonify({
                'error': 'Invalid criticality',
                'valid_values': valid_criticalities
            }), 400
        
        # Validate requirement type
        valid_types = ['presence_metadata', 'content_validation', 'validation_crosscheck', 'presence_signature']
        req_type = data['requirement_type']
        if req_type not in valid_types:
            return jsonify({
                'error': 'Invalid requirement type',
                'valid_values': valid_types
            }), 400
        
        # Validate weight (should be 1-20)
        weight = data['weight']
        if not isinstance(weight, int) or weight < 1 or weight > 20:
            return jsonify({
                'error': 'Weight must be an integer between 1 and 20'
            }), 400
        
        # Load existing rules to check for duplicates
        analyzer = ParcComplianceAnalyzer(parc_version)
        existing_rules = analyzer.get_rules()
        
        # Check if rule ID already exists
        if any(rule['id'] == rule_id for rule in existing_rules):
            return jsonify({
                'error': f'Rule with ID {rule_id} already exists'
            }), 409
        
        # Create new rule
        new_rule = {
            'id': rule_id,
            'parc_section': parc_section,
            'requirement_text': data['requirement_text'].strip(),
            'requirement_type': req_type,
            'criticality': criticality,
            'weight': weight,
            'validation_method': data.get('validation_method', '').strip(),
            'example_pass': data.get('example_pass', '').strip(),
            'example_fail': data.get('example_fail', '').strip(),
            'tags': data.get('tags', []),
            'parc_version': parc_version,
            'source_reference': data.get('source_reference', '').strip(),
            'created_at': datetime.now(timezone.utc).isoformat(),
            'created_by': 'admin'  # In production, get from JWT token
        }
        
        # Add to rules file (this is a simplified approach - in production, consider database storage)
        rules_path = os.path.join('parc_rules', parc_version)
        
        # Find the latest batch file or create a new one
        batch_files = [f for f in os.listdir(rules_path) if f.startswith('batch') and f.endswith('.json')]
        if batch_files:
            latest_batch = sorted(batch_files)[-1]
            batch_path = os.path.join(rules_path, latest_batch)
            
            # Load existing rules from the batch file
            with open(batch_path, 'r', encoding='utf-8') as f:
                batch_rules = json.load(f)
            
            # Add the new rule
            batch_rules.append(new_rule)
            
            # Write back to file
            with open(batch_path, 'w', encoding='utf-8') as f:
                json.dump(batch_rules, f, indent=4, ensure_ascii=False)
        else:
            # Create new batch file
            batch_path = os.path.join(rules_path, 'batch01.json')
            with open(batch_path, 'w', encoding='utf-8') as f:
                json.dump([new_rule], f, indent=4, ensure_ascii=False)
        
        current_app.logger.info(f"New PARC rule created: {rule_id}")
        
        return jsonify({
            'message': 'Rule created successfully',
            'rule': new_rule
        }), 201
        
    except Exception as e:
        current_app.logger.error(f"Create rule error: {str(e)}")
        return jsonify({
            'error': 'Rule creation failed',
            'message': str(e)
        }), 500


@rules_bp.route('/<parc_version>/<rule_id>', methods=['PUT'])
@jwt_required()
@require_admin
@log_activity('update_rule', 'rule')
def update_rule(parc_version, rule_id):
    """
    Update an existing PARC rule (Admin only).
    
    Expected JSON payload: Same as create_rule, but all fields are optional.
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'error': 'No update data provided'
            }), 400
        
        # Load existing rules
        analyzer = ParcComplianceAnalyzer(parc_version)
        rules = analyzer.get_rules()
        
        # Find the rule to update
        rule_index = -1
        target_rule = None
        
        for i, rule in enumerate(rules):
            if rule['id'] == rule_id:
                rule_index = i
                target_rule = rule
                break
        
        if not target_rule:
            return jsonify({
                'error': 'Rule not found'
            }), 404
        
        # Update allowed fields
        updateable_fields = [
            'parc_section', 'requirement_text', 'requirement_type', 'criticality', 
            'weight', 'validation_method', 'example_pass', 'example_fail', 
            'tags', 'source_reference'
        ]
        
        updated_rule = target_rule.copy()
        
        for field in updateable_fields:
            if field in data:
                if field == 'criticality' and data[field] not in ['critical', 'major', 'minor']:
                    return jsonify({
                        'error': f'Invalid criticality: {data[field]}'
                    }), 400
                
                if field == 'weight' and (not isinstance(data[field], int) or data[field] < 1 or data[field] > 20):
                    return jsonify({
                        'error': 'Weight must be an integer between 1 and 20'
                    }), 400
                
                if field == 'parc_section' and not validate_parc_section(data[field]):
                    return jsonify({
                        'error': 'Invalid PARC section format'
                    }), 400
                
                updated_rule[field] = data[field]
        
        # Add update metadata
        updated_rule['updated_at'] = datetime.now(timezone.utc).isoformat()
        updated_rule['updated_by'] = 'admin'  # In production, get from JWT token
        
        # Save back to file (simplified approach)
        # In production, implement proper file management or use database
        rules_path = os.path.join('parc_rules', parc_version)
        batch_files = [f for f in os.listdir(rules_path) if f.startswith('batch') and f.endswith('.json')]
        
        # Find which batch file contains this rule and update it
        rule_updated = False
        for batch_file in batch_files:
            batch_path = os.path.join(rules_path, batch_file)
            with open(batch_path, 'r', encoding='utf-8') as f:
                batch_rules = json.load(f)
            
            # Find and update the rule in this batch
            for i, rule in enumerate(batch_rules):
                if rule['id'] == rule_id:
                    batch_rules[i] = updated_rule
                    
                    # Write back to file
                    with open(batch_path, 'w', encoding='utf-8') as f:
                        json.dump(batch_rules, f, indent=4, ensure_ascii=False)
                    
                    rule_updated = True
                    break
            
            if rule_updated:
                break
        
        if not rule_updated:
            return jsonify({
                'error': 'Failed to update rule in storage'
            }), 500
        
        current_app.logger.info(f"PARC rule updated: {rule_id}")
        
        return jsonify({
            'message': 'Rule updated successfully',
            'rule': updated_rule
        })
        
    except Exception as e:
        current_app.logger.error(f"Update rule error: {str(e)}")
        return jsonify({
            'error': 'Rule update failed',
            'message': str(e)
        }), 500


@rules_bp.route('/<parc_version>/<rule_id>', methods=['DELETE'])
@jwt_required()
@require_admin
@log_activity('delete_rule', 'rule')
def delete_rule(parc_version, rule_id):
    """Delete a PARC rule (Admin only)."""
    try:
        # Load existing rules
        rules_path = os.path.join('parc_rules', parc_version)
        batch_files = [f for f in os.listdir(rules_path) if f.startswith('batch') and f.endswith('.json')]
        
        # Find and delete the rule
        rule_deleted = False
        for batch_file in batch_files:
            batch_path = os.path.join(rules_path, batch_file)
            with open(batch_path, 'r', encoding='utf-8') as f:
                batch_rules = json.load(f)
            
            # Find and remove the rule from this batch
            original_count = len(batch_rules)
            batch_rules = [rule for rule in batch_rules if rule['id'] != rule_id]
            
            if len(batch_rules) < original_count:
                # Rule was found and removed
                with open(batch_path, 'w', encoding='utf-8') as f:
                    json.dump(batch_rules, f, indent=4, ensure_ascii=False)
                
                rule_deleted = True
                break
        
        if not rule_deleted:
            return jsonify({
                'error': 'Rule not found'
            }), 404
        
        current_app.logger.info(f"PARC rule deleted: {rule_id}")
        
        return jsonify({
            'message': 'Rule deleted successfully'
        })
        
    except Exception as e:
        current_app.logger.error(f"Delete rule error: {str(e)}")
        return jsonify({
            'error': 'Rule deletion failed',
            'message': str(e)
        }), 500


@rules_bp.route('/categories', methods=['GET'])
@jwt_required()
def get_rule_categories():
    """Get all available rule categories/tags."""
    try:
        parc_version = request.args.get('parc_version', '2023')
        
        analyzer = ParcComplianceAnalyzer(parc_version)
        rules = analyzer.get_rules()
        
        # Collect all unique tags/categories
        categories = set()
        for rule in rules:
            categories.update(rule.get('tags', []))
        
        categories = sorted(list(categories))
        
        return jsonify({
            'categories': categories,
            'parc_version': parc_version
        })
        
    except Exception as e:
        current_app.logger.error(f"Get categories error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch rule categories'
        }), 500


@rules_bp.route('/stats', methods=['GET'])
@jwt_required()
def get_rules_stats():
    """Get statistics about PARC rules."""
    try:
        parc_version = request.args.get('parc_version', '2023')
        
        analyzer = ParcComplianceAnalyzer(parc_version)
        rules = analyzer.get_rules()
        
        # Calculate statistics
        stats = {
            'total_rules': len(rules),
            'by_criticality': {},
            'by_type': {},
            'by_category': {},
            'weight_distribution': {
                'min': min((r.get('weight', 0) for r in rules), default=0),
                'max': max((r.get('weight', 0) for r in rules), default=0),
                'avg': sum(r.get('weight', 0) for r in rules) / len(rules) if rules else 0
            }
        }
        
        # Group by criticality
        for rule in rules:
            criticality = rule.get('criticality', 'unknown')
            stats['by_criticality'][criticality] = stats['by_criticality'].get(criticality, 0) + 1
        
        # Group by type
        for rule in rules:
            req_type = rule.get('requirement_type', 'unknown')
            stats['by_type'][req_type] = stats['by_type'].get(req_type, 0) + 1
        
        # Group by category/tags
        for rule in rules:
            for tag in rule.get('tags', []):
                stats['by_category'][tag] = stats['by_category'].get(tag, 0) + 1
        
        return jsonify({
            'parc_version': parc_version,
            'statistics': stats
        })
        
    except Exception as e:
        current_app.logger.error(f"Get rules stats error: {str(e)}")
        return jsonify({
            'error': 'Failed to fetch rules statistics'
        }), 500


@rules_bp.route('/validate', methods=['POST'])
@jwt_required()
@require_admin
@validate_json('rules')
def validate_rules():
    """
    Validate a set of PARC rules for consistency and completeness.
    
    Expected JSON payload:
    {
        "rules": [array of rule objects],
        "check_duplicates": true,
        "check_references": true
    }
    """
    try:
        data = request.get_json()
        rules_to_validate = data['rules']
        check_duplicates = data.get('check_duplicates', True)
        check_references = data.get('check_references', True)
        
        validation_results = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'statistics': {}
        }
        
        # Check for duplicate IDs
        if check_duplicates:
            rule_ids = [rule.get('id') for rule in rules_to_validate]
            duplicates = [rule_id for rule_id in set(rule_ids) if rule_ids.count(rule_id) > 1]
            
            if duplicates:
                validation_results['valid'] = False
                validation_results['errors'].append({
                    'type': 'duplicate_ids',
                    'message': f'Duplicate rule IDs found: {duplicates}'
                })
        
        # Validate individual rules
        required_fields = ['id', 'parc_section', 'requirement_text', 'requirement_type', 'criticality', 'weight']
        
        for i, rule in enumerate(rules_to_validate):
            # Check required fields
            missing_fields = [field for field in required_fields if not rule.get(field)]
            if missing_fields:
                validation_results['valid'] = False
                validation_results['errors'].append({
                    'type': 'missing_fields',
                    'rule_index': i,
                    'rule_id': rule.get('id', f'rule_{i}'),
                    'message': f'Missing required fields: {missing_fields}'
                })
            
            # Validate field formats
            if rule.get('parc_section') and not validate_parc_section(rule['parc_section']):
                validation_results['warnings'].append({
                    'type': 'invalid_section_format',
                    'rule_id': rule.get('id'),
                    'message': f'Invalid PARC section format: {rule["parc_section"]}'
                })
            
            # Check weight range
            weight = rule.get('weight')
            if weight and (not isinstance(weight, int) or weight < 1 or weight > 20):
                validation_results['warnings'].append({
                    'type': 'invalid_weight',
                    'rule_id': rule.get('id'),
                    'message': f'Weight should be between 1-20, found: {weight}'
                })
        
        # Calculate statistics
        validation_results['statistics'] = {
            'total_rules': len(rules_to_validate),
            'valid_rules': len([r for r in rules_to_validate if all(r.get(f) for f in required_fields)]),
            'errors_count': len(validation_results['errors']),
            'warnings_count': len(validation_results['warnings'])
        }
        
        return jsonify(validation_results)
        
    except Exception as e:
        current_app.logger.error(f"Validate rules error: {str(e)}")
        return jsonify({
            'error': 'Rules validation failed',
            'message': str(e)
        }), 500
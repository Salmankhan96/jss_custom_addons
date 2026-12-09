{
    'name': 'JSS Quality',
    'version': '18.0.1.0.0',
    'summary': 'JSS Quality Management',
    'author': 'Salman Khan',

    'depends': [
        'base',
        'hr',
        'web',
    ],

    'data': [
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'views/induction_certificate_views.xml',
        'views/moe_certificate_views.xml',
        'views/sms_certificate_views.xml',
        'views/hf_certificate_views.xml',
        'views/car145_certificate_views.xml',
        'report/all_report_action.xml',
        'report/induction_certificate_template.xml',
        'report/moe_certificate_template.xml',
        'report/sms_certificate_template.xml',
        'report/hf_certificate_template.xml',
        'report/car145_certificate_template.xml',
    ],

    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
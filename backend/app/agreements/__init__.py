"""Agreement generator (spec: specs/agreement-generator/).

    templates/     what each agreement asks for and says
    validation.py  field rules
    autofill.py    fill the form from uploaded documents
    renderer.py    template + values -> agreement text
    exporter.py    agreement text -> .docx / .pdf
    service.py     save, list, read, update, delete
    schemas.py     request and response shapes
    router.py      HTTP routes
"""

# Generate the MAKEDOC GUI prompts. Arguments go straight to the Python script:
#   .\generation_script.ps1
#   .\generation_script.ps1 --tier micro --phase award-from-solicitation
python (Join-Path $PSScriptRoot "generation_script.py") @args
exit $LASTEXITCODE

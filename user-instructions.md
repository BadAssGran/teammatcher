# User instructions

## Teacher

    - Login: Use the superuser credentials to bypass the security check
    - Upload a CSV file containing student data
    - Set min and max team constraints
    - Adjust criteria weights
    - Click "Generate teams": the algorithm will run in a few seconds
    - Review results on the UI
    - Export CSV output with results

The new teams are added in the first empty column after "mode" column. If such column does not exists, a new 'teams' column is added on the CSV.

So one matching happens per button click. If more than one teams are required, the output of the first matching can be used for the second matching and so on. This decision was taken to separate completely matching, for cases where criteria and constraints change depending on the project (e.g. different tasks, different weights on criteria).

## Learner setup codes

To issue setup codes, prepare a UTF-8 roster CSV with a `student_id` header and
one learner per row. Run the command against the database the learners will use.

```sh
python manage.py issue_setup_codes roster.csv --output /path/to/private/setup_codes.csv
```

The command validates the entire roster before issuing any codes. It skips
learners who already have a password or an unused code. Use `--replace` and a
new output path to invalidate previously issued unused codes for that roster.
The output contains raw codes. Keep it outside the repository and share each
code privately with its learner.

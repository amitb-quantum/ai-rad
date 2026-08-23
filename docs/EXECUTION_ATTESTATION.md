# Execution attestation

Attached-project test evidence can be captured with `airad capture-execution`.
The command records the exact argv, working directory, declared conda environment,
environment inventory identity, approved source scope, target commit, evaluator,
start/end times, exit code, and hashes of declared output artifacts.

The receipt answers a bounded question: “what did this AI-RAD process invoke,
under which recorded context, and which bytes did it observe afterward?” It does
not prove that the interpreter, kernel, dependencies, or test code were honest.

The runner:

- accepts an argv rather than a shell command string;
- executes in the target repository's recorded root;
- uses the named conda environment declared at attach time;
- rejects missing or ambiguous required output artifacts; and
- binds imported JUnit evidence to the receipt.

It is not a sandbox. The command has the invoking user's filesystem and network
access unless the surrounding operating environment restricts them. Do not run
untrusted commands or repositories on a sensitive workstation. Isolation,
resource limits, network policy, and artifact signing are external responsibilities.

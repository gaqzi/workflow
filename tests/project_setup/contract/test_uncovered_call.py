"""The fake bd refuses any call the contract suite does not cover."""
import subprocess
from dataclasses import dataclass

from project_setup.scripts import env_with_first_on_path


@dataclass(frozen=True)
class Refusal:
    exit_code: int
    error_output: str


def test_the_fake_bd_exits_97_and_names_a_call_no_contract_case_covers(fake_bin):
    done = subprocess.run(
        ["bd", "list", "--json"], env=env_with_first_on_path(fake_bin),
        capture_output=True, text=True,
    )

    assert Refusal(done.returncode, done.stderr) == Refusal(
        97, "fake bd: call not covered by the contract: list --json\n"
    )

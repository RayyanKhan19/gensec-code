# HW6: Local Password Strength Checker

A secure, local Python utility for assessing password strength without transmitting, storing, or logging sensitive data.

## Features
- **Local Standard Library Only**: Built using Python 3 standard library (`getpass`, `re`, `argparse`, `sys`, `unittest`).
- **Hidden Input**: Uses `getpass.getpass()` for interactive hidden entry so passwords are not displayed on screen.
- **Zero Persistence / Logging**: Entered passwords are processed entirely in memory and never saved to file, logged, or echoed back.
- **Approximate Evaluation**: Assesses length, character variety, common password patterns, and repetition without claiming exact entropy or crack times.
- **Input Boundaries**: Safely handles empty input, `EOF`, `Ctrl+C`, and rejects inputs over 1024 characters.
- **Demo Mode**: Includes `--demo` mode with fictional sample passwords.

## How to Run

### Interactive Mode
Run the tool interactively:

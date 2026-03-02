import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from argparse import ArgumentParser
import os
from pathlib import Path

from core.sandbox import Sandbox
from core.session import Session
from dataset.dataloader import load_problem
from llm.openai_utils import MODEL_TYPE

BASE_DIR = Path(__file__).resolve().parent

def main(args):
    sandbox = Sandbox(
        init_toolpath=str(BASE_DIR / "init_tools"),
        model_type=args.model_type,
    )
    if args.file_path == "":
        problem = load_problem("", args.context, args.instruction)
    else:
        problem = load_problem(Path(args.file_path), args.context, args.instruction)
    session = Session(
        problem,
        output_dir=Path(args.output_dir),
        model_type=args.model_type,
        sandbox=sandbox,
        verbose=args.verbose,
        max_step=args.max_step,
        no_color_print=args.no_color_print,
    )
    session.run()

if __name__ == "__main__":
    parser = ArgumentParser()
    # parser.add_argument(
    #     "--instruction", type=str,
    #     default='I want to calculate the revenue for each transaction in the sales table considering corresponding retail price and discount. Please help me do this in a new column with header "Revenue". Then create a pivot table in a new sheet to show the counts of the websites on which boomerangs were sold. Finally, plot a bar chart in this new sheet for the pivot table with chart title "Sales frequency by website" and without legends.',
    # )
    # parser.add_argument("--file_path", type=str, default="example_sheets/BoomerangSales.xlsx")
    # parser.add_argument("--context", type=str, default="")

    parser.add_argument("--instruction", type=str, default="")
    parser.add_argument("--file_path", type=str, default="")
    parser.add_argument("--context", type=str, default="")

    parser.add_argument("--output_dir", type=str, default="./output")
    parser.add_argument("--model_type", type=MODEL_TYPE, choices=list(MODEL_TYPE), default=MODEL_TYPE.GPT_41)
    
    parser.add_argument("--verbose", action="store_true", default=False, help="show verbosed output.")
    parser.add_argument("--max_step", type=int, default=10, help="maximum number of interaction steps between the model and the environment.")
    parser.add_argument("--no_color_print", action="store_true", default=False, help="If true, do not use color to print the messages.")
    args = parser.parse_args()
    main(args)

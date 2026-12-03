# command to run this script from python is
# for lab pc:
# import os
# os.chdir(r"C:\MSC.Software\Digimat\working")
# exec(open('automatic_coupon_generation.py').read())

# for office pc:
# import os
# os.chdir(r"C:\MSC.Software\Digimat2018\Digimat\working")
# exec(open('automatic_coupon_generation.py').read())

import os
import math
from random import randint
from loguru import logger
import datetime
import tqdm

import subprocess
from pathlib import Path

# run digimat to get digimat generated .inps
# modify .daf file
# os.getcwd()

# adjust this
# pc="lab"
pc = "office"

digimat_path = r"C:\MSC.Software\Digimat\2025.1\DigimatFE\exec\DigimatFE.bat"


def generate_daf(
    new_daf_name: str,
    num_samples: int,
    template_directory: str,
    output_dir: str,
    template_file_name: str = "Template",
):

    with open(f"{template_directory}/{template_file_name}.daf", "r") as in_file:
        template_daf_lines = in_file.readlines()

    fill_len = int(math.log10(num_samples)) + 1
    for i in range(num_samples):
        state_number = str(i).zfill(fill_len)
        name = f"{new_daf_name}_{state_number}"
        with open(f"{output_dir}/{name}.daf", "w") as out_file:
            for line in template_daf_lines:
                if line == "name = Template\n":
                    line = f"name = {name}\n"
                if line == "random_seed = 1\n":
                    line = f"random_seed = {str(randint(1**10, 9**10))}\n"
                out_file.write(line)
                
def generate_single_daf(
    new_daf_name: str,
    template_directory: str,
    output_dir: str,
    template_file_name: str = "Template",
):
    print(new_daf_name)
    with open(f"{template_directory}/{template_file_name}.daf", "r") as in_file:
        template_daf_lines = in_file.readlines()
    name = new_daf_name
    with open(f"{output_dir}/{name}.daf", "w") as out_file:
        for line in template_daf_lines:
            if line == "name = Template\n":
                line = f"name = {name}\n"
            if line == "random_seed = 1\n":
                line = f"random_seed = {str(randint(1**10, 9**10))}\n"
            out_file.write(line)

def create_rve(daf_file_path:str, daf_name:str, output_path:str,log_path:str):
    logs_dir = f"{output_path}\\logs"
    if os.path.isdir(logs_dir) == False:
        os.mkdir(logs_dir)
    text = f"{digimat_path} -runFEWorkflow input={daf_file_path}\\{daf_name}.daf workingDir={output_path} >> {logs_dir}\\output-{daf_name}.txt 2>&1"
    os.system(text)
    
def batched_run(
    daf_file_path: str,
    output_path: str,
    log_path:str,
    timeout_s: float,
):
    daf_dir = Path(daf_file_path)
    out_dir = Path(output_path)

    filenames = list(daf_dir.glob("*.daf"))

    for daf_path in tqdm.tqdm(filenames, desc="Processing RVE Generation"):
        log_file = Path(log_path) / f"output-{daf_path.stem}.txt"

        # Avoid shell=True and pass each argument as a list.
        command = [
            str(digimat_path),
            "-runFEWorkflow",
            f"input={daf_path}",
            f"workingDir={out_dir}",
        ]

        try:
            with open(log_file, "w", encoding="utf-8") as log:
                subprocess.run(
                    command,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=timeout_s,
                    check=False,
                )

        except subprocess.TimeoutExpired:
            with open(log_file, "a", encoding="utf-8") as log:
                log.write(
                    f"\n\nTIMEOUT: Digimat was killed after {timeout_s} seconds.\n"
                )

        except OSError as exc:
            with open(log_file, "a", encoding="utf-8") as log:
                log.write(f"\n\nFAILED TO START DIGIMAT: {exc}\n")


if __name__ == "__main__":
    generate_daf(
        template_file_name="Template",
        new_daf_name="test",
        num_samples=5,
        template_directory=r"C:\Users\harryhz\Documents\digimat_scripts\digimat\Template",
        output_dir=r"C:\Users\harryhz\Documents\digimat_scripts\digimat\Template\test",
    )

    batched_run(
        daf_file_path=r"C:\Users\harryhz\Documents\digimat_scripts\digimat\Template\test",
        output_path=r"D:\digimat_test",
        timeout_s= 30*60,
    )

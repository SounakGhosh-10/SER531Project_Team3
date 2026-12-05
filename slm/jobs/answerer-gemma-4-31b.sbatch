#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J answerer-gemma-4-31b
#SBATCH -N 1
#SBATCH -G a100:2
#SBATCH -C a100_80
#SBATCH -c 16
#SBATCH --mem=120G
#SBATCH -t 0-12:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/answerer-gemma-4-31b_%j.log
# Method C answerer job: google/gemma-4-31B-it on 2 A100 80 GB (tensor parallel 2).
#   sbatch slm/jobs/answerer-gemma-4-31b.sbatch                                   # everything
#   sbatch slm/jobs/answerer-gemma-4-31b.sbatch --graphs human --questions T1 --seeds 1    # a small test
/scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/run_answerer.sh gemma-4-31b 2 "$@"

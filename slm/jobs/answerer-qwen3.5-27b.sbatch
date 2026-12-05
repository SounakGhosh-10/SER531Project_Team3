#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J answerer-qwen3.5-27b
#SBATCH -N 1
#SBATCH -G a100:1
#SBATCH -C a100_80
#SBATCH -c 16
#SBATCH --mem=120G
#SBATCH -t 0-12:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/answerer-qwen3.5-27b_%j.log
# Method C answerer job: Qwen/Qwen3.5-27B on 1 A100 80 GB (tensor parallel 1).
#   sbatch slm/jobs/answerer-qwen3.5-27b.sbatch                                   # everything
#   sbatch slm/jobs/answerer-qwen3.5-27b.sbatch --graphs human --questions T1 --seeds 1    # a small test
/scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/run_answerer.sh qwen3.5-27b 1 "$@"

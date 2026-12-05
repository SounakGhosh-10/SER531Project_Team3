#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J gemma-4-31b-check
#SBATCH -N 1
#SBATCH -G a100:2
#SBATCH -C a100_80
#SBATCH -c 16
#SBATCH --mem=120G
#SBATCH -t 0-01:30
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/gemma-4-31b-check_%j.log
# Template: qwen3.5-27b-tp2.sbatch (two A100 80 GB, tensor parallel 2). Checks that vLLM 0.33.0
# serves google/gemma-4-31B-it text-only in bfloat16 with no quantization.
/scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/serve_check.sh gemma-4-31b 2

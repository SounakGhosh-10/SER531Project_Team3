#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J qwen3.5-9b-r2
#SBATCH -G a100:1
#SBATCH -C a100_80
#SBATCH -c 16
#SBATCH --mem=80G
#SBATCH -t 0-04:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/qwen3.5-9b-r2_%j.log
# Round 2 (twelve questions). Qwen3.5-9B: one 80 GB A100, bf16, three seeds concurrently.
/scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/run_model_r2.sh 9b 1

#!/bin/bash
#SBATCH -A grp_bshettah
#SBATCH -p public
#SBATCH -q public
#SBATCH -J qwen3.5-27b
#SBATCH -G a100:1
#SBATCH -C a100_80
#SBATCH -c 16
#SBATCH --mem=120G
#SBATCH -t 0-06:00
#SBATCH -o /scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/logs/qwen3.5-27b_%j.log
# Qwen3.5-27B: one 80 GB A100, bf16, three seeds concurrently.
/scratch/sghos104/SER531Project/SER531Project_Team3/slm/jobs/run_model.sh 27b 1

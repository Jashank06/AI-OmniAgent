import time
import subprocess
import os
import sys
from datetime import datetime, timedelta
import asyncio

# Configure which platforms to skip if desired
SKIP_PLATFORMS = os.environ.get("JOB_BOT_SKIP_PLATFORMS", "")

def get_seconds_until_9am_ist():
    """Calculate seconds until next 9:00 AM IST (UTC +5:30)."""
    # Current UTC time
    now_utc = datetime.utcnow()
    # Current IST time
    now_ist = now_utc + timedelta(hours=5, minutes=30)
    
    # Target 9:00 AM today in IST
    target = now_ist.replace(hour=9, minute=0, second=0, microsecond=0)
    
    # If it's already past 9 AM IST, target 9 AM tomorrow
    if now_ist >= target:
        target += timedelta(days=1)
    
    diff = target - now_ist
    return int(diff.total_seconds())

def run_job_bot():
    print(f"\n[{datetime.now()}] 🚀 Initiating daily Job Bot run...")
    
    # Base command: run all platforms with external apply enabled
    cmd = [
        sys.executable, 
        "tools/job_bot_orchestrator.py", 
        "--all",
        "--external",
        "--headless"
    ]
    
    # Add skip platforms if defined
    if SKIP_PLATFORMS:
        cmd.extend(["--skip", SKIP_PLATFORMS])
        
    try:
        print(f"[{datetime.now()}] Running command: {' '.join(cmd)}")
        # Use subprocess.run for cleaner synchronous execution in the daemon
        result = subprocess.run(
            cmd,
            stdout=sys.stdout,
            stderr=sys.stderr,
            text=True
        )
        
        if result.returncode == 0:
            print(f"[{datetime.now()}] ✅ Daily Job Bot run completed successfully!")
        else:
            print(f"[{datetime.now()}] ❌ Job Bot run exited with code {result.returncode}")
            
    except Exception as e:
        print(f"[{datetime.now()}] ⚠️ Error running Job Bot: {e}")

def main():
    print("=" * 60)
    print(" 🤖 OmniAgent — Job Bot Daily Daemon (9 AM IST Schedule)")
    print(f" ⏭️ Skipped platforms: {SKIP_PLATFORMS if SKIP_PLATFORMS else 'None'}")
    print("=" * 60)
    
    # Check if we should run immediately (first run)
    # If the container just started, it's often better to run once immediately
    # Unless it's very close to 9 AM.
    print(f"[{datetime.now()}] Starting scheduler...")
    
    # Initial run check
    run_job_bot()
    
    while True:
        wait_seconds = get_seconds_until_9am_ist()
        next_run = datetime.now() + timedelta(seconds=wait_seconds)
        
        print(f"[{datetime.now()}] ⏳ Next run scheduled for: {next_run.strftime('%Y-%m-%d %H:%M:%S')} (IST approx)")
        print(f"[{datetime.now()}] 😴 Sleeping for {wait_seconds // 3600}h {(wait_seconds % 3600) // 60}m...")
        
        try:
            # Sleep in smaller chunks to be responsive to signals if needed
            # But for a simple daemon, long sleep is fine
            time.sleep(wait_seconds)
            run_job_bot()
        except KeyboardInterrupt:
            print(f"\n[{datetime.now()}] 👋 Daemon stopped by user.")
            break

if __name__ == "__main__":
    main()

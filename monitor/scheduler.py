from apscheduler.schedulers.background import BackgroundScheduler
import yaml
import logging
import os
from monitor.rbi_scraper import RBIScraper
from monitor.sebi_scraper import SEBIScraper
from intelligence.database import get_all_circulars

logging.basicConfig(level=logging.INFO)

def load_monitor_config():
    try:
        with open('config.yaml', 'r') as f:
            return yaml.safe_load(f).get('monitor', {})
    except Exception:
        return {"enabled": False, "demo_mode": False, "poll_interval_hours": 6}

def run_pipeline_for_new(circular_data):
    logging.info(f"New circular detected: {circular_data['title']}")
    # Full pipeline triggers from here (Layer 1 -> 6)
    pass

def poll_sources():
    config = load_monitor_config()
    
    if config.get('demo_mode', False):
        logging.info("Demo mode active. Replaying from demo_data/")
        demo_dir = os.path.join('demo_data')
        if os.path.exists(demo_dir):
            files = sorted(os.listdir(demo_dir))
            # simulate passing first unread
            for f in files:
                if f.endswith('.pdf'):
                    run_pipeline_for_new({
                        "title": f"Demo Circular {f}",
                        "source": "DEMO",
                        "release_date": "2024-01-01",
                        "local_path": os.path.join(demo_dir, f)
                    })
                    break
        return

    scrapers = []
    if "RBI" in config.get('sources', []):
        scrapers.append(RBIScraper())
    if "SEBI" in config.get('sources', []):
        scrapers.append(SEBIScraper())
        
    existing = get_all_circulars()
    existing_titles = {c['title'] for c in existing}
    
    for scraper in scrapers:
        results = scraper.fetch_index()
        for res in results:
            if res['title'] not in existing_titles:
                run_pipeline_for_new(res)

def start_scheduler():
    config = load_monitor_config()
    if not config.get('enabled', False):
        return None
        
    scheduler = BackgroundScheduler()
    interval = config.get('poll_interval_hours', 6)
    
    scheduler.add_job(poll_sources, 'interval', hours=interval)
    scheduler.start()
    logging.info(f"Started scheduler with interval {interval} hours.")
    return scheduler

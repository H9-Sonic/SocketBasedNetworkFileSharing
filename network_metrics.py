import threading, json, pandas as pd
from datetime import datetime

class NetworkMetrics:
    #create metrics logger as both json and csv
    def __init__(self, json_path='metrics.json', csv_path='metrics.csv'):
        #set up empty list to store metrics
        self.metrics = []
        #thread lock to prevent data corruption or missing entries
        self.lock = threading.Lock()
        #storing file paths for json and csv
        self.json_path = json_path
        self.csv_path = csv_path
    
    #adds a new metric entry to list
    def log(self, entry):
        with self.lock:
            #using datetime.now to add timestamp to entry
            entry['timestamp'] = datetime.now().isoformat()
            #append metric entry to self.metrics inside a thread safe lock
            self.metrics.append(entry)

    #saves all collected metrics to both json and csv files
    def save(self):
        with self.lock:
            if self.metrics:
                with open(self.json_path, 'w') as f:
                    #dump self.metrics list to .json file
                    json.dump(self.metrics, f, indent=4)
                #convert list to pandas dataframe to be used to go to .csv
                pd.DataFrame(self.metrics).to_csv(self.csv_path, index=False)
                print(f"[METRICS] Saved {len(self.metrics)} entries to {self.csv_path}")
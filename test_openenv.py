import asyncio
from sre_triage_env.server.sre_triage_env_environment import SreTriageEnvironment
from sre_triage_env.models import SreTriageAction

def test_environment_local():
    print("Initializing environment...")
    env = SreTriageEnvironment()
    
    print("Testing generic reset...")
    obs1 = env.reset()
    assert obs1.dataset_metadata is not None
    print(f"  -> Generated: {obs1.action_result}")
    
    print("Testing parameterized reset (db_timeout)...")
    obs2 = env.reset(scenario_type="db_timeout", seed=123)
    assert obs2.dataset_metadata["scenario_type"] == "db_timeout"
    assert obs2.dataset_metadata["seed"] == 123
    print(f"  -> Generated dataset_metadata: {obs2.dataset_metadata}")
    
    print("Testing action execution (check_alerts)...")
    action = SreTriageAction(action_type="check_alerts")
    obs3 = env.step(action)
    print(f"  -> Result: {obs3.action_result}")
    print(f"  -> Alerts: {obs3.active_alerts}")
    
    print("Testing action execution (remediate)...")
    action = SreTriageAction(
        action_type="remediate", 
        target_service="user-db", 
        parameters={"action": "scale_up", "target_service": "user-db"}
    )
    obs4 = env.step(action)
    print(f"  -> Result: {obs4.action_result}")
    print(f"  -> Intermediate Reward: {obs4.reward}")
    
    # Must wait for verify_fix to end task
    action = SreTriageAction(action_type="verify_fix")
    obs5 = env.step(action)
    print(f"  -> Result: {obs5.action_result}")
    print(f"  -> Final Score/Reward for episode: {obs5.reward}")
    print(f"  -> Episode done: {obs5.done}")
    
    print("✅ Local environment testing completed successfully.")

if __name__ == "__main__":
    test_environment_local()

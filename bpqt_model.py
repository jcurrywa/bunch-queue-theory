"""BPQT model - V12 model + V13-style attempt-rate convergence (RECONSTRUCTED)."""
import mesa, numpy as np
from enum import Enum

class AgentType(Enum):
    PASSIVE = 1; NORMAL = 2; AGGRESSIVE = 3

TYPE_COEFFICIENTS = {AgentType.PASSIVE: 0.3, AgentType.NORMAL: 0.7, AgentType.AGGRESSIVE: 1.0}

class QueueAgent(mesa.Agent):
    def __init__(self, model, agent_type, aggression_coeff=None):
        super().__init__(model)
        self.agent_type = agent_type
        self.type_coeff = aggression_coeff if aggression_coeff is not None else TYPE_COEFFICIENTS[agent_type]
        self.urgency = np.random.uniform(0.3, 1.0)
        self.social_inhibition = np.random.uniform(0.2, 0.8)
        self.exited = False
        self.entry_time = None
        self.latency = None
        self.steps_alive = 0
        self.move_attempts = 0     # V12: counts every step (denominator)
        self.move_successes = 0
        self.intent_count = 0      # V13 candidate: steps where agent decided to move

    @property
    def behavior_score(self):
        base = self.type_coeff * self.urgency / self.social_inhibition
        if self.pos:
            n = self.model.grid.get_neighbors(self.pos, moore=True, include_center=False, radius=2)
            density = 1.0 + len(n) * 0.05
        else:
            density = 1.0
        return base * density

    def step(self):
        if self.exited or self.pos is None:
            return
        if self.entry_time is None:
            self.entry_time = self.model.steps
        x, y = self.pos
        move_prob = min(self.behavior_score, 1.0)
        self.move_attempts += 1
        if np.random.random() < move_prob:
            self.intent_count += 1
            new_y = y - 1
            if new_y < 0:
                self.model.grid.remove_agent(self)
                self.exited = True
                self.latency = self.model.steps - self.entry_time
                self.model.exited_count += 1
                self.model.record_agent(self)
                self.model.moves_this_step += 1
                return
            new_pos = (x, new_y)
            contents = self.model.grid.get_cell_list_contents([new_pos])
            max_occ = 3 if self.type_coeff >= 0.9 else 2 if self.type_coeff >= 0.6 else 1
            if len(contents) < max_occ:
                self.model.grid.move_agent(self, new_pos)
                self.move_successes += 1
                self.model.moves_this_step += 1

    def update_coeff(self, use_attempt_rate):
        if self.move_attempts < 5:
            return
        rate = (self.intent_count if use_attempt_rate else self.move_successes) / self.move_attempts
        self.type_coeff = 1.0 if rate > 0.60 else 0.3 if rate < 0.30 else 0.7

class BunchQueueModel(mesa.Model):
    def __init__(self, n_agents=100, width=20, height=30, pct_aggressive=0.85,
                 pct_normal=0.10, mode='fixed', converge_every=20, seed=None):
        super().__init__()
        if seed is not None:
            np.random.seed(seed)
        self.width, self.height = width, height
        self.steps = 0; self.exited_count = 0; self.total_agents = n_agents
        self.mode = mode; self.converge_every = converge_every; self.moves_this_step = 0
        self.idle_history = []; self.util_history = []; self.coeff_history = []
        self.latencies = {t: [] for t in AgentType}
        self.grid = mesa.space.MultiGrid(width, height, torus=False)
        n_aggr = int(n_agents * pct_aggressive); n_norm = int(n_agents * pct_normal)
        n_pass = n_agents - n_aggr - n_norm
        if mode == 'fixed':
            types = [AgentType.AGGRESSIVE]*n_aggr + [AgentType.NORMAL]*n_norm + [AgentType.PASSIVE]*n_pass
            np.random.shuffle(types)
            for at in types: self._place(QueueAgent(self, at))
        elif mode == 'random':
            for _ in range(n_agents):
                r = np.random.random()
                if r < pct_aggressive: c, at = np.random.uniform(0.7, 1.0), AgentType.AGGRESSIVE
                elif r < pct_aggressive + pct_normal: c, at = np.random.uniform(0.4, 0.7), AgentType.NORMAL
                else: c, at = np.random.uniform(0.3, 0.5), AgentType.PASSIVE
                self._place(QueueAgent(self, at, aggression_coeff=c))
        elif mode in ('convergent', 'convergent_attempt'):
            for _ in range(n_agents):
                c = np.random.uniform(0.3, 1.0)
                at = AgentType.AGGRESSIVE if c >= 0.7 else AgentType.NORMAL if c >= 0.5 else AgentType.PASSIVE
                self._place(QueueAgent(self, at, aggression_coeff=c))

    def _place(self, agent):
        self.grid.place_agent(agent, (np.random.randint(0, self.width),
                                      np.random.randint(self.height // 2, self.height)))

    def record_agent(self, a):
        if a.latency is not None: self.latencies[a.agent_type].append(a.latency)

    def step(self):
        self.steps += 1; self.moves_this_step = 0
        if self.mode in ('convergent', 'convergent_attempt') and self.steps % self.converge_every == 0:
            ua = self.mode == 'convergent_attempt'
            for a in self.agents:
                if not a.exited: a.update_coeff(ua)
        self.agents.shuffle_do("step")
        active = self.total_agents - self.exited_count
        if active > 0:
            util = min(self.moves_this_step / active, 1.0); idle = 1.0 - util
        else:
            util, idle = 1.0, 0.0
        self.idle_history.append(idle); self.util_history.append(util)
        co = [a.type_coeff for a in self.agents if not a.exited]
        if co: self.coeff_history.append(float(np.mean(co)))

    def run(self, max_steps=500):
        for _ in range(max_steps):
            self.step()
            if self.exited_count >= self.total_agents: break
        return self.exited_count

    def get_metrics(self):
        idle = np.mean(self.idle_history) if self.idle_history else 0
        util = np.mean(self.util_history) if self.util_history else 0
        p = self.latencies[AgentType.PASSIVE]
        fc = self.coeff_history[-1] if self.coeff_history else 0
        return idle, util, (np.mean(p) if p else 0), fc

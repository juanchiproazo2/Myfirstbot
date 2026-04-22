from rlbot.agents.base_agent import BaseAgent, SimpleControllerState
import math


class Bot(BaseAgent):

    def initialize_agent(self):
        self.controller = SimpleControllerState()

        # Jump state
        self.has_jumped = False
        self.double_jump_used = False
        self.jump_timer = 0

    # ---------------------------------------------------------
    # MAIN LOOP
    # ---------------------------------------------------------
    def get_output(self, packet):

        car = packet.game_cars[self.index]
        car_loc = car.physics.location
        ball = packet.game_ball.physics.location

        # Detect kickoff (with tolerance)
        kickoff = (
            abs(ball.x) < 1 and
            abs(ball.y) < 1 and
            abs(packet.game_ball.physics.velocity.x) < 1 and
            abs(packet.game_ball.physics.velocity.y) < 1
        )

        if kickoff:
            return self.do_kickoff(packet)

        # Decide if we should jump (ONLY when useful)
        should_jump = (
            ball.z > 200 and
            abs(ball.x - car_loc.x) < 200 and
            abs(ball.y - car_loc.y) < 200
        )

        if should_jump:
            jump_controls = self.do_jump(packet)
            if jump_controls is not None:
                return jump_controls

        return self.chase_ball(packet)

    # ---------------------------------------------------------
    # JUMP LOGIC (single + front flip)
    # ---------------------------------------------------------
    def do_jump(self, packet):
    car = packet.game_cars[self.index]
    on_ground = car.has_wheel_contact

    ctrl = SimpleControllerState()

    # FIRST JUMP (must be on ground)
    if on_ground and not self.has_jumped:
        ctrl.jump = True
        self.has_jumped = True
        self.jump_timer = 0
        return ctrl

    # After leaving ground → handle jump timing
    if self.has_jumped:
        self.jump_timer += 1

        # Hold jump briefly for height
        if self.jump_timer < 5:
            ctrl.jump = True
            return ctrl

        # SECOND JUMP (flip)
        if not self.double_jump_used:
            ctrl.jump = True
            ctrl.pitch = -1  # forward flip
            self.double_jump_used = True
            return ctrl

    # Reset after landing
    if on_ground and self.has_jumped:
        self.has_jumped = False
        self.double_jump_used = False
        self.jump_timer = 0

    return None

    # ---------------------------------------------------------
    # KICKOFF ROUTINE
    # ---------------------------------------------------------
    def do_kickoff(self, packet):
        ctrl = SimpleControllerState()

        car = packet.game_cars[self.index]
        car_loc = car.physics.location
        car_rot = car.physics.rotation.yaw

        angle_to_center = math.atan2(-car_loc.y, -car_loc.x)
        angle_diff = self.normalize_angle(angle_to_center - car_rot)

        ctrl.throttle = 1.0
        ctrl.steer = max(-1, min(1, angle_diff * 3.0))
        ctrl.boost = abs(angle_diff) < 0.3
        ctrl.ballcam = False

        # Add flip for faster kickoff
        speed = self.get_speed(car)
        if speed > 1000:
            flip = self.do_jump(packet)
            if flip:
                flip.pitch = -1
                return flip

        return ctrl

    # ---------------------------------------------------------
    # BALL CHASING
    # ---------------------------------------------------------
    def chase_ball(self, packet):
        ctrl = SimpleControllerState()

        car = packet.game_cars[self.index]
        car_loc = car.physics.location
        ball = packet.game_ball.physics.location

        dx = ball.x - car_loc.x
        dy = ball.y - car_loc.y

        distance = math.hypot(dx, dy)

        angle_to_ball = math.atan2(dy, dx)
        car_rot = car.physics.rotation.yaw
        angle_diff = self.normalize_angle(angle_to_ball - car_rot)

        # Steering
        ctrl.steer = max(-1, min(1, angle_diff * 3.0))

        # Throttle control
        if distance > 1500:
            ctrl.throttle = 1.0
        elif distance > 300:
            ctrl.throttle = 0.6
        else:
            ctrl.throttle = 0.3

        # Boost logic
        speed = self.get_speed(car)
        facing_ball = abs(angle_diff) < 0.25
        ctrl.boost = facing_ball and distance > 800 and speed < 2200

        ctrl.ballcam = True

        return ctrl

    # ---------------------------------------------------------
    # HELPERS
    # ---------------------------------------------------------
    def normalize_angle(self, angle):
        while angle > math.pi:
            angle -= 2 * math.pi
        while angle < -math.pi:
            angle += 2 * math.pi
        return angle

    def get_speed(self, car):
        vel = car.physics.velocity
        return math.hypot(vel.x, vel.y)
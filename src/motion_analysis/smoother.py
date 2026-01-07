"""
Motion smoothing filters to reduce jitter and noise.
"""

import numpy as np
from typing import List, Optional, Dict
from collections import deque
from scipy.signal import butter, filtfilt


class OneEuroFilter:
    """
    One Euro Filter for smooth, low-latency filtering.
    Reference: http://cristal.univ-lille.fr/~casiez/1euro/
    """
    
    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.007, 
                 d_cutoff: float = 1.0):
        """
        Initialize One Euro Filter.
        
        Args:
            min_cutoff: Minimum cutoff frequency
            beta: Speed coefficient
            d_cutoff: Cutoff frequency for derivative
        """
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        
        self.x_prev = None
        self.dx_prev = 0.0
        self.t_prev = None
    
    def __call__(self, x: float, t: float) -> float:
        """
        Filter a value.
        
        Args:
            x: Input value
            t: Timestamp
        
        Returns:
            Filtered value
        """
        if self.x_prev is None:
            self.x_prev = x
            self.t_prev = t
            return x
        
        # Calculate time delta
        dt = t - self.t_prev
        
        if dt <= 0:
            return self.x_prev
        
        # Calculate derivative
        dx = (x - self.x_prev) / dt
        
        # Filter derivative
        edx = self._smooth(dx, self.dx_prev, self._alpha(dt, self.d_cutoff))
        
        # Calculate cutoff frequency
        cutoff = self.min_cutoff + self.beta * abs(edx)
        
        # Filter value
        filtered = self._smooth(x, self.x_prev, self._alpha(dt, cutoff))
        
        # Update state
        self.x_prev = filtered
        self.dx_prev = edx
        self.t_prev = t
        
        return filtered
    
    def _smooth(self, x: float, x_prev: float, alpha: float) -> float:
        """Exponential smoothing."""
        return alpha * x + (1 - alpha) * x_prev
    
    def _alpha(self, dt: float, cutoff: float) -> float:
        """Calculate alpha coefficient."""
        tau = 1.0 / (2 * np.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)
    
    def reset(self):
        """Reset filter state."""
        self.x_prev = None
        self.dx_prev = 0.0
        self.t_prev = None


class MovingAverageFilter:
    """Simple moving average filter."""
    
    def __init__(self, window_size: int = 5):
        """
        Initialize moving average filter.
        
        Args:
            window_size: Size of averaging window
        """
        self.window_size = window_size
        self.values = deque(maxlen=window_size)
    
    def __call__(self, value: float) -> float:
        """
        Filter a value.
        
        Args:
            value: Input value
        
        Returns:
            Filtered value
        """
        self.values.append(value)
        return np.mean(self.values)
    
    def reset(self):
        """Reset filter state."""
        self.values.clear()


class ExponentialMovingAverageFilter:
    """Exponential moving average filter."""
    
    def __init__(self, alpha: float = 0.3):
        """
        Initialize EMA filter.
        
        Args:
            alpha: Smoothing factor (0 to 1, higher = less smoothing)
        """
        self.alpha = alpha
        self.value = None
    
    def __call__(self, value: float) -> float:
        """
        Filter a value.
        
        Args:
            value: Input value
        
        Returns:
            Filtered value
        """
        if self.value is None:
            self.value = value
            return value
        
        self.value = self.alpha * value + (1 - self.alpha) * self.value
        return self.value
    
    def reset(self):
        """Reset filter state."""
        self.value = None


class KalmanFilter:
    """Simple 1D Kalman filter."""
    
    def __init__(self, process_variance: float = 1e-5, 
                 measurement_variance: float = 1e-1):
        """
        Initialize Kalman filter.
        
        Args:
            process_variance: Process noise variance
            measurement_variance: Measurement noise variance
        """
        self.process_variance = process_variance
        self.measurement_variance = measurement_variance
        
        self.estimate = None
        self.error_covariance = 1.0
    
    def __call__(self, measurement: float) -> float:
        """
        Filter a measurement.
        
        Args:
            measurement: Input measurement
        
        Returns:
            Filtered estimate
        """
        if self.estimate is None:
            self.estimate = measurement
            return measurement
        
        # Prediction
        prediction = self.estimate
        prediction_error = self.error_covariance + self.process_variance
        
        # Update
        kalman_gain = prediction_error / (prediction_error + self.measurement_variance)
        self.estimate = prediction + kalman_gain * (measurement - prediction)
        self.error_covariance = (1 - kalman_gain) * prediction_error
        
        return self.estimate
    
    def reset(self):
        """Reset filter state."""
        self.estimate = None
        self.error_covariance = 1.0


class LandmarkSmoother:
    """Smoother for all pose landmarks."""
    
    def __init__(self, filter_type: str = "one_euro", 
                 num_landmarks: int = 33,
                 **filter_params):
        """
        Initialize landmark smoother.
        
        Args:
            filter_type: Type of filter ("one_euro", "moving_average", "ema", "kalman")
            num_landmarks: Number of landmarks
            **filter_params: Filter-specific parameters
        """
        self.filter_type = filter_type
        self.num_landmarks = num_landmarks
        self.filter_params = filter_params
        
        # Create filters for each landmark coordinate
        self.filters = self._create_filters()
    
    def _create_filters(self) -> Dict:
        """Create filter instances for all landmarks."""
        filters = {}
        
        for i in range(self.num_landmarks):
            for coord in ['x', 'y', 'z']:
                key = f"{i}_{coord}"
                filters[key] = self._create_filter()
        
        return filters
    
    def _create_filter(self):
        """Create a single filter instance."""
        if self.filter_type == "one_euro":
            return OneEuroFilter(**self.filter_params)
        elif self.filter_type == "moving_average":
            return MovingAverageFilter(**self.filter_params)
        elif self.filter_type == "ema":
            return ExponentialMovingAverageFilter(**self.filter_params)
        elif self.filter_type == "kalman":
            return KalmanFilter(**self.filter_params)
        else:
            raise ValueError(f"Unknown filter type: {self.filter_type}")
    
    def smooth(self, landmarks: np.ndarray, timestamp: float = 0.0) -> np.ndarray:
        """
        Smooth all landmarks.
        
        Args:
            landmarks: Landmark array (N, 3 or 4)
            timestamp: Current timestamp (for time-based filters)
        
        Returns:
            Smoothed landmark array
        """
        smoothed = landmarks.copy()
        
        for i in range(min(self.num_landmarks, len(landmarks))):
            for j, coord in enumerate(['x', 'y', 'z']):
                if j >= landmarks.shape[1]:
                    break
                
                key = f"{i}_{coord}"
                value = landmarks[i, j]
                
                # Apply appropriate filter
                if self.filter_type == "one_euro":
                    smoothed[i, j] = self.filters[key](value, timestamp)
                else:
                    smoothed[i, j] = self.filters[key](value)
        
        return smoothed
    
    def reset(self):
        """Reset all filters."""
        for filter_obj in self.filters.values():
            filter_obj.reset()


class VelocityConstraint:
    """Constrain velocity to prevent unrealistic motion."""
    
    def __init__(self, max_velocity: float = 10.0):
        """
        Initialize velocity constraint.
        
        Args:
            max_velocity: Maximum allowed velocity (units per second)
        """
        self.max_velocity = max_velocity
        self.prev_value = None
        self.prev_time = None
    
    def __call__(self, value: float, timestamp: float) -> float:
        """
        Constrain value based on velocity.
        
        Args:
            value: Input value
            timestamp: Current timestamp
        
        Returns:
            Constrained value
        """
        if self.prev_value is None:
            self.prev_value = value
            self.prev_time = timestamp
            return value
        
        dt = timestamp - self.prev_time
        if dt <= 0:
            return self.prev_value
        
        # Calculate velocity
        velocity = (value - self.prev_value) / dt
        
        # Constrain velocity
        if abs(velocity) > self.max_velocity:
            velocity = np.sign(velocity) * self.max_velocity
            value = self.prev_value + velocity * dt
        
        self.prev_value = value
        self.prev_time = timestamp
        
        return value
    
    def reset(self):
        """Reset constraint state."""
        self.prev_value = None
        self.prev_time = None


class AccelerationConstraint:
    """Constrain acceleration to prevent jitter."""
    
    def __init__(self, max_acceleration: float = 100.0):
        """
        Initialize acceleration constraint.
        
        Args:
            max_acceleration: Maximum allowed acceleration (units per second^2)
        """
        self.max_acceleration = max_acceleration
        self.prev_velocity = 0.0
        self.prev_value = None
        self.prev_time = None
    
    def __call__(self, value: float, timestamp: float) -> float:
        """
        Constrain value based on acceleration.
        
        Args:
            value: Input value
            timestamp: Current timestamp
        
        Returns:
            Constrained value
        """
        if self.prev_value is None:
            self.prev_value = value
            self.prev_time = timestamp
            return value
        
        dt = timestamp - self.prev_time
        if dt <= 0:
            return self.prev_value
        
        # Calculate velocity and acceleration
        velocity = (value - self.prev_value) / dt
        acceleration = (velocity - self.prev_velocity) / dt
        
        # Constrain acceleration
        if abs(acceleration) > self.max_acceleration:
            acceleration = np.sign(acceleration) * self.max_acceleration
            velocity = self.prev_velocity + acceleration * dt
            value = self.prev_value + velocity * dt
        
        self.prev_velocity = velocity
        self.prev_value = value
        self.prev_time = timestamp
        
        return value
    
    def reset(self):
        """Reset constraint state."""
        self.prev_velocity = 0.0
        self.prev_value = None
        self.prev_time = None

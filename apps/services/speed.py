def is_speed_stopped(speed: float) -> bool:
    """
    スピードが0かどうかを判定する

    Args:
        speed (float): スピード

    Returns:
        bool: スピードが0ならTrue、それ以外ならFalse
    """
    return speed == 0.0
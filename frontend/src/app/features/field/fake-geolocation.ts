/** The id the fake hands out for the one watch it supports. */
export const FAKE_WATCH_ID = 7;

export function fakePosition(latitude: number, timestamp: number): GeolocationPosition {
  return {
    coords: { latitude, longitude: 67.01, accuracy: 12 },
    timestamp,
  } as GeolocationPosition;
}

export function fakePositionError(code: number): GeolocationPositionError {
  return {
    code,
    PERMISSION_DENIED: 1,
    POSITION_UNAVAILABLE: 2,
    TIMEOUT: 3,
  } as GeolocationPositionError;
}

/**
 * A stand-in for navigator.geolocation for tests: records the watches that were started and
 * cleared, and lets a test deliver positions and errors. Call remove() when the test ends.
 */
export function installFakeGeolocation() {
  let onPosition: PositionCallback = () => undefined;
  let onError: PositionErrorCallback = () => undefined;
  const fake = {
    watchesStarted: 0,
    clearedWatchIds: [] as number[],
    deliver: (position: GeolocationPosition) => onPosition(position),
    fail: (error: GeolocationPositionError) => onError(error),
    remove: () => Reflect.deleteProperty(navigator, 'geolocation'),
  };
  Object.defineProperty(navigator, 'geolocation', {
    configurable: true,
    value: {
      watchPosition: (success: PositionCallback, failure: PositionErrorCallback) => {
        onPosition = success;
        onError = failure;
        fake.watchesStarted += 1;
        return FAKE_WATCH_ID;
      },
      clearWatch: (id: number) => fake.clearedWatchIds.push(id),
    },
  });
  return fake;
}

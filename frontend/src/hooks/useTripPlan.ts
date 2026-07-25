import { useCallback, useState } from "react";
import { createTrip, getTrip, TripError } from "../api/client";
import type { TripInput, TripPlan } from "../types/trip";

interface State {
  plan: TripPlan | null;
  loading: boolean;
  error: TripError | null;
}

export function useTripPlan() {
  const [state, setState] = useState<State>({
    plan: null,
    loading: false,
    error: null,
  });

  const submit = useCallback(async (input: TripInput) => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const plan = await createTrip(input);
      setState({ plan, loading: false, error: null });
      window.history.replaceState(null, "", `#/trips/${plan.id}`);
    } catch (e) {
      const err =
        e instanceof TripError
          ? e
          : new TripError("network", "Could not reach the server.", null);
      setState((s) => ({ ...s, loading: false, error: err }));
    }
  }, []);

  const load = useCallback(async (id: string) => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const plan = await getTrip(id);
      setState({ plan, loading: false, error: null });
    } catch (e) {
      const err =
        e instanceof TripError
          ? e
          : new TripError("network", "Could not load that trip.", null);
      setState((s) => ({ ...s, loading: false, error: err }));
    }
  }, []);

  return { ...state, submit, load };
}

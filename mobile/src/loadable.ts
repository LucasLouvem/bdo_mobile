import { AppError, unknownError } from './errors';

export type Loadable<T> =
  | { status: 'loading' }
  | { status: 'error'; error: AppError }
  | { status: 'success'; value: T };

export const LOADING = { status: 'loading' } as const;

export async function load<T>(promise: Promise<T>): Promise<Loadable<T>> {
  try {
    return { status: 'success', value: await promise };
  } catch (error) {
    return { status: 'error', error: error instanceof AppError ? error : unknownError() };
  }
}

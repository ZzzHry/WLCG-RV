"""Python translations of the authors' ARDO.m and zoa_bts.m.

Normalized iteration/FE progress is supplied by the caller. The fixed-budget
checks use the original progress, and the timed experiments use elapsed time.
"""
import math
import numpy as np


def midpoint_bounds(candidate, current, lower, upper):
    candidate = candidate.copy()
    high = candidate > upper
    low = candidate < lower
    candidate[high] = (current[high] + upper[high]) / 2
    candidate[low] = (current[low] + lower[low]) / 2
    return candidate


def reflect(values, lower, upper):
    result = np.asarray(values).copy()
    low = result < lower
    result = np.where(low, 2*lower-result, result)
    high = result > upper
    result = np.where(high, 2*upper-result, result)
    width = upper-lower + np.finfo(float).eps
    result = lower + np.mod(result-lower, 2*width)
    result = np.where(result > upper, 2*upper-result, result)
    return np.clip(result, lower, upper)


def ardo(population, iterations, lower, upper, dimension, objective, progress=None):
    lower = np.full(dimension, lower)
    upper = np.full(dimension, upper)
    alpha = (upper-lower)*.02
    beta = 1.5
    sigma_u = (math.gamma(1+beta)*math.sin(math.pi*beta/2) /
               (math.gamma((1+beta)/2)*beta*2**((beta-1)/2)))**(1/beta)
    positions = lower+(upper-lower)*np.random.rand(population,dimension)
    fitness = np.array([objective(x) for x in positions])
    best_index = int(np.argmin(fitness))
    best = fitness[best_index]
    best_position = positions[best_index].copy()
    past = best
    c1, c2 = .3, .4
    history = []
    for iteration in range(1,iterations+1):
        fraction = progress() if progress else iteration/iterations
        fr = (1-fraction)**3*np.exp(-5*fraction)
        indices = np.argsort(fitness,kind="stable")
        ranks = np.argsort(indices)+1
        adjacency = np.exp(-(fitness[:,None]-fitness[None,:])**2/(.01*best)**2)
        crowd = np.max(np.abs(np.linalg.eigvalsh(adjacency)))/population
        gains = [0,0,0]
        roles = [0,0,0]
        for i in range(population):
            rank = int(ranks[i])
            if rank <= c1*population:
                role = 0
                step = (np.random.randn(dimension)*sigma_u /
                        np.abs(np.random.randn(dimension))**(1/beta))
                candidate = positions[i]+alpha*step
            elif rank <= (c1+c2)*population:
                role = 1
                better = positions[indices[np.random.randint(rank)]]
                worse = positions[indices[np.random.randint(rank-1,population)]]
                peer = positions[indices[np.random.randint(population)]]
                mask = np.random.rand(dimension) > .9
                noise = mask*np.random.normal(0,fr*(upper-lower))
                if np.random.rand() > crowd:
                    candidate = positions[i]+np.random.rand(dimension)*(peer-positions[i])+noise
                else:
                    candidate = positions[i]+np.random.rand(dimension)*(better-worse)+noise
            else:
                role = 2
                peer1 = positions[indices[np.random.randint(rank)]]
                peer2 = positions[indices[np.random.randint(rank)]]
                mask = np.random.rand(dimension) > .9
                noise = mask*np.random.normal(0,fr*(upper-lower))
                leader = peer1 if np.random.rand() > crowd else best_position
                candidate = leader+np.random.rand(dimension)*(peer2-positions[i])+noise
            roles[role] += 1
            candidate = midpoint_bounds(candidate,positions[i],lower,upper)
            value = objective(candidate)
            if value <= fitness[i]:
                positions[i],fitness[i] = candidate,value
                if value <= best:
                    best,best_position = value,candidate.copy()
                    gains[role] += 1
            assert np.isfinite(best) and best > 0
        t0,t00 = .5*(1-fraction),1-fraction
        t1,t2,_ = np.array(gains)/(sum(gains)+1e-6)
        forward = np.tanh((past-best)/(.0001*best))
        mobility = max(.1,(1-crowd)*forward)
        p12 = mobility*.5*max(0,1-t1-t0)
        p21 = mobility*.1*min(1,t1+t0)
        p23 = mobility*.5*max(0,1-t1-t2-t00)
        p32 = mobility*.1*min(1,t1+t2+t00)
        new_c1 = c1-c1*p12+c2*p21
        new_c2 = c2-c2*p21-c2*p23+c1*p12+(1-c1-c2)*p32
        c1,c2 = max(0,new_c1),max(0,new_c2)
        past = best
        history.append(dict(best=float(best),roles=roles,gains=gains,
                            crowd=float(crowd),c1=float(c1),c2=float(c2)))
    return best,best_position,history


def zoa(population, evaluations, lower, upper, dimension, objective, progress=None):
    lower = np.full(dimension,lower)
    upper = np.full(dimension,upper)
    positions = np.random.rand(population,dimension)
    for _ in range(10):
        positions = 4*positions*(1-positions)
    positions = reflect(lower+positions*(upper-lower),lower,upper)
    fitness = np.array([objective(x) for x in positions])
    count = population
    best_index = int(np.argmin(fitness))
    best = fitness[best_index]
    best_position = positions[best_index].copy()
    history = []
    while count < evaluations:
        fraction = progress() if progress else count/evaluations
        alpha = .5+1.5*fraction
        gamma = np.tanh(alpha*(1+fraction**3)*np.sin(2*np.pi*np.random.rand())*
                        np.cos(2*np.pi*np.random.rand()))
        active = np.array([i for i in range(population) if i != best_index])
        old = positions[active].copy()
        old_fitness = fitness[active].copy()
        number = len(active)
        random3 = np.random.rand(number,dimension)
        partners = np.random.randint(population,size=number)
        guided = gamma*random3*(best_position-positions[partners])
        switching = np.random.rand(number)
        random_scale = np.random.rand(number,dimension)
        theta = 2*np.pi*np.random.rand(number,dimension)
        deceptive = random_scale*np.sin(theta)*(best_position-old)
        same = partners==active
        while np.any(same):
            partners[same] = np.random.randint(population,size=np.count_nonzero(same))
            same = partners==active
        social = np.random.rand(number,dimension)*(positions[partners]-old)
        candidates = reflect(old+guided+np.where((switching>.5)[:,None],deceptive,social),lower,upper)
        for k,i in enumerate(active):
            if count >= evaluations:
                break
            value = objective(candidates[k])
            count += 1
            if value < old_fitness[k]:
                positions[i],fitness[i] = candidates[k],value
                if value < best:
                    best,best_position,best_index = value,candidates[k].copy(),int(i)
        if count >= evaluations:
            break
        fraction = progress() if progress else count/evaluations
        radius = np.mean(upper-lower)*.1*(1-fraction)**3+1e-10
        dimensions = np.random.permutation(dimension)[:min(2,dimension)]
        base = best_position.copy()
        local_best,local_position = best,base.copy()
        if dimension > 1:
            r1,r2 = np.random.randn(2),np.random.randn(2)
            u = r1/(np.linalg.norm(r1)+1e-12)
            v = r2-np.dot(r2,u)*u
            v /= np.linalg.norm(v)+1e-12
            phi = 2*np.pi*np.random.rand()
            for angle in np.arange(6)*np.pi/3:
                if count >= evaluations:
                    break
                offset = radius*(np.cos(angle+phi)*u+np.sin(angle+phi)*v)
                candidate = base.copy()
                candidate[dimensions] += offset
                candidate = reflect(candidate,lower,upper)
                value = objective(candidate)
                count += 1
                if value < local_best:
                    local_best,local_position = value,candidate.copy()
        if local_best >= best:
            for coordinate in dimensions:
                for direction in (-1,1):
                    if count >= evaluations:
                        break
                    candidate = base.copy()
                    candidate[coordinate] += direction*np.random.rand()*radius
                    candidate = reflect(candidate,lower,upper)
                    value = objective(candidate)
                    count += 1
                    if value < local_best:
                        local_best,local_position = value,candidate.copy()
                if count >= evaluations:
                    break
        if local_best < best:
            best,best_position = local_best,local_position.copy()
            positions[best_index],fitness[best_index] = best_position,best
        history.append(dict(evaluations=count,best=float(best)))
    return best,best_position,history
